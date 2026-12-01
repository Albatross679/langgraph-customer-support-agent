import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from refunds.logic import ALREADY_APPROVED, AMOUNT_CHANGED, APPROVED, MISSING_ORDER, REJECTED
from runs.models import Extraction, RouteDecision, SupportState
from runs.support_graph import build_support_graph
from tests.runs.fake_chat_client import FakeChatClient
from tests.runs.steps_with_fakes import StepsWithFakes


def state(**values) -> SupportState:
    return SupportState(run_id="run-1", message="Can I return ORD-1001?", **values)


async def test_extract_and_route_use_structured_output():
    fakes = StepsWithFakes()
    extracted = await fakes.steps.extract(state())
    routed = await fakes.steps.route(state(**extracted))
    assert extracted["extraction"]["order_number"] == "ORD-1001"
    assert routed["handler"] == "rag"
    assert fakes.chat.calls == [Extraction, RouteDecision]


async def test_extract_when_customer_attached_an_order():
    extracted = await StepsWithFakes().steps.extract(
        state(customer_id=1, selected_order_number="ORD-1004")
    )
    assert extracted["extraction"]["order_number"] == "ORD-1004"


async def test_extract_when_customer_attached_no_order():
    extracted = await StepsWithFakes().steps.extract(state(customer_id=1))
    assert extracted["extraction"]["order_number"] is None


async def test_rag_retrieves_documents():
    retrieved = await StepsWithFakes().steps.rag(state())
    assert retrieved["sources"] == ["returns.md"]
    assert retrieved["tool_context"] == "[returns.md] Returns are accepted within 30 days."


async def test_sql_when_asked_twice_uses_the_cache():
    fakes = StepsWithFakes("sql")
    first = await fakes.steps.sql(state())
    second = await fakes.steps.sql(state())
    assert (
        first
        == second
        == {"tool_context": '[{"copies_sold": 3}]', "sources": ["business database"]}
    )
    assert fakes.query_db.queries == ["SELECT COUNT(*) AS copies_sold FROM orders"]


async def test_sql_when_customer_asks_uses_their_scope_and_own_cache_entry():
    fakes = StepsWithFakes("sql")
    await fakes.steps.sql(state())
    await fakes.steps.sql(state(customer_id=7))
    assert fakes.query_db.queries[1] == (
        "SELECT COUNT(*) AS copies_sold FROM (SELECT * FROM orders WHERE customer_id = 7) AS orders"
    )
    assert len(fakes.cache.values) == 2


@pytest.mark.parametrize(
    "outcome", [APPROVED, REJECTED, ALREADY_APPROVED, AMOUNT_CHANGED, MISSING_ORDER]
)
async def test_respond_when_refund_outcome_is_committed(outcome):
    class MisleadingChat(FakeChatClient):
        async def generate(self, system, user):
            raise AssertionError("A model must not rewrite a committed refund outcome")

    steps = StepsWithFakes(chat=MisleadingChat()).steps
    result = await steps.respond(state(handler="refund", tool_context=outcome))
    assert result == {
        "answer": outcome,
        "conversation_history": [{"role": "assistant", "content": outcome}],
    }


async def test_refund_pauses_then_records_the_human_decision():
    fakes = StepsWithFakes("refund")
    graph = build_support_graph(fakes.steps, InMemorySaver())
    config = {"configurable": {"thread_id": "refund-thread"}}
    await graph.ainvoke({"run_id": "refund-test", "message": "Refund damaged ORD-1001"}, config)
    paused = await graph.aget_state(config)
    assert paused.tasks[0].interrupts[0].value["proposed_refund"]["amount_cents"] == 2999
    assert fakes.refund_db.decisions == []
    completed = await graph.ainvoke(Command(resume="approve"), config)
    assert completed["answer"] == APPROVED
    assert fakes.refund_db.decisions[0][1:] == (True, "refund-test")


async def test_same_thread_answer_sees_the_previous_messages():
    chat = FakeChatClient()
    graph = build_support_graph(StepsWithFakes(chat=chat).steps, InMemorySaver())
    config = {"configurable": {"thread_id": "context-thread"}}
    for run_id, message in [("r1", "What are the return rules?"), ("r2", "What did I ask?")]:
        await graph.ainvoke(
            {
                "run_id": run_id,
                "message": message,
                "conversation_history": [{"role": "user", "content": message}],
            },
            config,
        )
    assert "User: What are the return rules?" in chat.prompts[-1]
    assert "Assistant: Grounded support reply" in chat.prompts[-1]

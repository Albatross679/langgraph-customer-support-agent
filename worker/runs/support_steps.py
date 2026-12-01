from langgraph.types import interrupt

from help.logic import context_text
from runs.logic import (
    EXTRACT_PROMPT,
    RESPOND_PROMPT,
    ROUTE_PROMPT,
    SQL_PROMPT,
    apply_selected_order,
    assistant_turn,
    respond_input,
    route_input,
)
from runs.models import Extraction, RefundProposal, RouteDecision, SqlPlan, SupportState


# application: one method per graph node. Each returns the state values it changes.
class SupportSteps:
    def __init__(self, chat, help_actions, store_query_actions, refund_actions):
        self.chat = chat
        self.help_actions = help_actions
        self.store_query_actions = store_query_actions
        self.refund_actions = refund_actions

    async def extract(self, state: SupportState) -> dict:
        extraction = await self.chat.structured(Extraction, EXTRACT_PROMPT, state.message)
        extraction = apply_selected_order(
            extraction, state.customer_id, state.selected_order_number
        )
        return {"extraction": extraction.model_dump()}

    async def route(self, state: SupportState) -> dict:
        if state.extraction is None:
            raise ValueError("Extraction is missing")
        decision = await self.chat.structured(RouteDecision, ROUTE_PROMPT, route_input(state))
        return {"routing": decision.model_dump(), "handler": decision.handler}

    async def rag(self, state: SupportState) -> dict:
        chunks = await self.help_actions.search(state.message)
        return {
            "tool_context": context_text(chunks) or "No help document was retrieved.",
            "sources": [chunk.document_name for chunk in chunks],
        }

    async def sql(self, state: SupportState) -> dict:
        plan = await self.chat.structured(SqlPlan, SQL_PROMPT, state.message)
        result = await self.store_query_actions.run_query(plan.sql, state.customer_id)
        return {"tool_context": result.rows_json(), "sources": ["business database"]}

    async def prepare_refund(self, state: SupportState) -> dict:
        if state.extraction is None:
            raise ValueError("Extraction is missing")
        proposal = await self.refund_actions.propose(
            state.extraction.order_number, state.extraction.issue_type
        )
        return {"proposed_refund": proposal.model_dump()}

    async def refund(self, state: SupportState) -> dict:
        # The proposal was checkpointed by prepare_refund. Resuming never recalculates it.
        if state.proposed_refund is None:
            raise ValueError("Proposed refund is missing")
        proposal: RefundProposal = state.proposed_refund
        decision = interrupt({"proposed_refund": proposal.model_dump()})
        if decision not in {"approve", "reject"}:
            raise ValueError("Decision must be approve or reject")
        outcome = await self.refund_actions.decide(proposal, decision == "approve", state.run_id)
        return {
            "proposed_refund": proposal.model_dump(),
            "decision": decision,
            "tool_context": outcome,
            "sources": ["fake business data"],
        }

    async def respond(self, state: SupportState) -> dict:
        if state.handler == "refund":
            # A committed refund outcome is a fact. No model may turn a refusal into a promise.
            if not state.tool_context:
                raise ValueError("A trusted refund action outcome is required")
            answer = state.tool_context
        else:
            answer = await self.chat.generate(RESPOND_PROMPT, respond_input(state))
        return {"answer": answer, "conversation_history": [assistant_turn(answer)]}

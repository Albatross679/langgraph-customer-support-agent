from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from runs.logic import choose_handler
from runs.models import SupportState
from runs.support_steps import SupportSteps


def build_support_graph(
    steps: SupportSteps, checkpointer: BaseCheckpointSaver | None
) -> CompiledStateGraph:
    """extract -> route -> [rag | sql | prepare_refund -> refund] -> respond"""
    builder = StateGraph(SupportState)
    builder.add_node("extract", steps.extract)
    builder.add_node("route", steps.route)
    builder.add_node("rag", steps.rag)
    builder.add_node("sql", steps.sql)
    builder.add_node("prepare_refund", steps.prepare_refund)
    builder.add_node("refund", steps.refund)
    builder.add_node("respond", steps.respond)
    builder.add_edge(START, "extract")
    builder.add_edge("extract", "route")
    builder.add_conditional_edges(
        "route", choose_handler, {"rag": "rag", "sql": "sql", "refund": "prepare_refund"}
    )
    builder.add_edge("prepare_refund", "refund")
    for handler in ("rag", "sql", "refund"):
        builder.add_edge(handler, "respond")
    builder.add_edge("respond", END)
    return builder.compile(checkpointer=checkpointer)

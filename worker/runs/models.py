"""Run records, job payloads and the graph state.

Extraction, RouteDecision, RefundProposal, RunStatus, Run, RunAgentJob and ResumeAgentJob are
copies of the classes in server/runs/models.py and must stay identical.
e2e/test_shared_models.py checks this.
"""

from datetime import datetime
from operator import add
from typing import Annotated, Literal

from pydantic import BaseModel, Field

type RunState = Literal["queued", "running", "awaiting_approval", "completed", "failed"]


class Extraction(BaseModel):
    order_number: str | None = Field(default=None, description="Store order number, if present")
    product_title: str | None = Field(
        default=None, description="Movie title or box set name, if present"
    )
    media_format: Literal["Blu-ray", "DVD", "4K UHD", "box set", "unknown"] = Field(
        default="unknown", description="Physical format the message is about"
    )
    issue_type: Literal[
        "billing",
        "shipping",
        "returns",
        "refund",
        "damaged_disc",
        "region_code",
        "preorder",
        "sales_query",
        "general",
    ] = Field(default="general", description="What the customer needs help with")
    sentiment: Literal["positive", "neutral", "frustrated", "angry"] = Field(
        default="neutral", description="Tone of the message"
    )


class RouteDecision(BaseModel):
    lane: Literal["billing", "shipping", "returns", "general"] = Field(
        description="Support team that owns the message"
    )
    handler: Literal["rag", "sql", "refund"] = Field(
        description="rag answers from help documents, sql from store data, refund starts a review"
    )
    rationale: str = Field(description="One sentence on why this lane and handler fit")


class RefundProposal(BaseModel):
    order_number: str = Field(description="Order the refund is for, or unknown")
    amount_cents: int = Field(description="Amount to refund in US cents, fixed when proposed")
    currency: Literal["USD"] = Field(default="USD", description="Refund currency")
    reason: str = Field(description="Issue type behind the refund, with any problem noted")


class RunStatus(BaseModel):
    run_id: str = Field(description="Run id")
    thread_id: str = Field(description="Conversation the run belongs to")
    status: RunState = Field(description="Where the run stands")
    created_at: datetime | None = Field(default=None, description="When the run was submitted")
    message_preview: str | None = Field(
        default=None, description="First 200 characters of the message, whitespace collapsed"
    )
    extraction: Extraction | None = Field(default=None, description="Fields read from the message")
    route: RouteDecision | None = Field(default=None, description="Lane and handler chosen")
    proposed_refund: RefundProposal | None = Field(
        default=None, description="Refund waiting for, or given, a decision"
    )
    answer: str | None = Field(default=None, description="Reply shown to the customer")
    error: str | None = Field(default=None, description="Why the run failed")


class Run(RunStatus):
    """The stored run record. The API returns only the RunStatus fields."""

    message: str | None = Field(default=None, description="Full customer message")
    customer_id: int | None = Field(default=None, description="Identified customer, if any")
    order_number: str | None = Field(default=None, description="Order the customer attached")
    sources: list[str] | None = Field(
        default=None, description="Help documents or data the answer was based on"
    )
    tool_context: str | None = Field(
        default=None, description="Retrieved text, SQL rows, or refund outcome given to the reply"
    )


class RunAgentJob(BaseModel):
    run_id: str = Field(description="Run to execute")
    thread_id: str = Field(description="Conversation whose checkpoint the run uses")
    message: str = Field(description="Customer message")
    customer_id: int | None = Field(default=None, description="Identified customer, if any")
    order_number: str | None = Field(default=None, description="Order the customer attached")


class ResumeAgentJob(BaseModel):
    run_id: str = Field(description="Paused run to resume")
    thread_id: str = Field(description="Conversation whose checkpoint is paused")
    decision: Literal["approve", "reject"] = Field(description="Employee decision on the refund")


class SqlPlan(BaseModel):
    sql: str = Field(
        description="One read-only PostgreSQL SELECT query against customers, products, or orders"
    )
    explanation: str = Field(description="One sentence on what the query counts or lists")


class RunUpdate(BaseModel):
    """Fields a worker changes on a stored run. Only fields set explicitly are written."""

    status: RunState = Field(description="Where the run stands")
    extraction: Extraction | None = Field(default=None, description="Fields read from the message")
    route: RouteDecision | None = Field(default=None, description="Lane and handler chosen")
    proposed_refund: RefundProposal | None = Field(
        default=None, description="Refund waiting for, or given, a decision"
    )
    answer: str | None = Field(default=None, description="Reply shown to the customer")
    error: str | None = Field(default=None, description="Why the run failed")
    sources: list[str] | None = Field(
        default=None, description="Help documents or data the answer was based on"
    )
    tool_context: str | None = Field(
        default=None, description="Retrieved text, SQL rows, or refund outcome given to the reply"
    )


class StoredRun(BaseModel):
    run: Run = Field(description="The stored run")
    decision: Literal["approve", "reject"] | None = Field(
        default=None, description="Decision an employee recorded, if any"
    )


class RecoverAgentJob(BaseModel):
    run_id: str = Field(description="Unfinished run to continue from its stored record")


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"] = Field(description="Who wrote this message")
    content: str = Field(description="Message text")


class SupportState(BaseModel):
    """The LangGraph state of one conversation thread.

    Nodes return plain dicts made with model_dump(), so checkpoints hold JSON values only.
    """

    run_id: str = Field(description="Run that last wrote this thread")
    message: str = Field(description="Customer message of the current run")
    customer_id: int | None = Field(default=None, description="Identified customer, if any")
    selected_order_number: str | None = Field(
        default=None, description="Order the identified customer attached"
    )
    extraction: Extraction | None = Field(default=None, description="Fields read from the message")
    routing: RouteDecision | None = Field(default=None, description="Lane and handler chosen")
    handler: Literal["rag", "sql", "refund"] | None = Field(
        default=None, description="Handler node that runs after routing"
    )
    tool_context: str | None = Field(
        default=None, description="Retrieved text, SQL rows, or refund outcome"
    )
    sources: list[str] | None = Field(
        default=None, description="Help documents or data the answer was based on"
    )
    proposed_refund: RefundProposal | None = Field(
        default=None, description="Refund checkpointed before the human decision"
    )
    decision: Literal["approve", "reject"] | None = Field(
        default=None, description="Human decision on the refund"
    )
    answer: str | None = Field(default=None, description="Reply shown to the customer")
    conversation_history: Annotated[list[ChatTurn], add] = Field(
        default_factory=list, description="Every message in the thread, oldest first"
    )

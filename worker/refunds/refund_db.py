from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from refunds.errors import DecisionMismatchError, RefundLedgerConflictError
from refunds.logic import refund_outcome
from refunds.models import LockedOrder, RecordedDecision
from runs.models import RefundProposal


# infrastructure: the orders, refund_actions and refund_decisions tables
class RefundDB:
    def __init__(self, pool: AsyncConnectionPool):
        self.pool = pool

    async def order_amount_cents(self, order_number: str) -> int | None:
        async with self.pool.connection() as conn:
            result = await conn.execute(
                """SELECT o.quantity * p.price_cents
                   FROM orders o JOIN products p ON p.id = o.product_id
                   WHERE o.order_number = %s""",
                (order_number,),
            )
            row = await result.fetchone()
        return row[0] if row else None

    async def record_decision(
        self, proposal: RefundProposal, approved: bool, request_id: str
    ) -> str:
        """Commit a decision and its permitted order change together, once per request id.

        Reading the order and writing the decision happen in one transaction that holds a lock
        per request id and a row lock on the order, so concurrent decisions cannot both act.
        A repeat of the same request returns the outcome recorded the first time.
        """
        async with self.pool.connection() as conn, conn.transaction():
            # Serializes repeats of one request, even when the order does not exist.
            await conn.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (request_id,)
            )
            async with conn.cursor(row_factory=dict_row) as cur:
                await cur.execute(
                    "SELECT order_number, approved, outcome FROM refund_decisions "
                    "WHERE request_id = %s",
                    (request_id,),
                )
                previous = await cur.fetchone()
                if previous:
                    recorded = RecordedDecision.model_validate(previous)
                    if (
                        recorded.approved != approved
                        or recorded.order_number != proposal.order_number
                    ):
                        raise DecisionMismatchError(
                            "A different decision is already recorded for this request"
                        )
                    return recorded.outcome
                await cur.execute(
                    """SELECT o.refund_status, o.quantity * p.price_cents AS amount_cents,
                              EXISTS (
                                SELECT 1 FROM refund_actions a WHERE a.order_number = o.order_number
                              ) AS action_exists
                       FROM orders o JOIN products p ON p.id = o.product_id
                       WHERE o.order_number = %s FOR UPDATE OF o""",
                    (proposal.order_number,),
                )
                row = await cur.fetchone()
                order = LockedOrder.model_validate(row) if row else None
                outcome = refund_outcome(order, proposal, approved)
                if (
                    outcome.kind == "already_approved"
                    and order
                    and order.refund_status != "approved"
                ):
                    # Repair an employee edit that cleared the status of a ledger-approved order.
                    await cur.execute(
                        "UPDATE orders SET refund_status = 'approved' WHERE order_number = %s",
                        (proposal.order_number,),
                    )
                if outcome.kind == "approved":
                    await cur.execute(
                        """INSERT INTO refund_actions (order_number, request_id, amount_cents)
                           VALUES (%s, %s, %s) ON CONFLICT (order_number) DO NOTHING
                           RETURNING order_number""",
                        (proposal.order_number, request_id, proposal.amount_cents),
                    )
                    if await cur.fetchone() is None:
                        raise RefundLedgerConflictError("Refund ledger conflicts with order status")
                if outcome.kind in {"approved", "rejected"}:
                    await cur.execute(
                        """UPDATE orders SET refund_status = %s
                           WHERE order_number = %s AND refund_status IN ('none', 'rejected')""",
                        (outcome.kind, proposal.order_number),
                    )
                await cur.execute(
                    "INSERT INTO refund_decisions (request_id, order_number, approved, outcome) "
                    "VALUES (%s, %s, %s, %s)",
                    (request_id, proposal.order_number, approved, outcome.message),
                )
                return outcome.message

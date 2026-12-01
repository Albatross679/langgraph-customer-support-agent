class DecisionMismatchError(ValueError):
    """A request id already holds a different decision."""


class RefundLedgerConflictError(ValueError):
    """The refund ledger and the order disagree about an approved refund."""

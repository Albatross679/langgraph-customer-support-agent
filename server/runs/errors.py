class RunNotFoundError(Exception):
    pass


class OrderNotOwnedError(Exception):
    """The attached order does not belong to the identified customer."""


class OrderNeedsCustomerError(Exception):
    """An order was attached without a customer identity."""


class ThreadOwnerMissingError(Exception):
    pass


class ThreadOwnerMismatchError(Exception):
    pass


class DailyLimitReachedError(Exception):
    pass


class DecisionConflictError(Exception):
    """The run is not paused, or a different decision was already recorded."""

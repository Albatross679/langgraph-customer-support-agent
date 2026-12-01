class OrderNotFoundError(Exception):
    pass


class DuplicateOrderError(Exception):
    pass


class UnknownOrderReferenceError(Exception):
    """The order names a customer or product that does not exist."""


class OrderInUseError(Exception):
    pass

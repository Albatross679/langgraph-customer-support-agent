class UnsafeQueryError(ValueError):
    """The model wrote SQL that is not one read-only query over the business tables."""

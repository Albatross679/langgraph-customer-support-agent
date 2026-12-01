class RunNotOwnedError(ValueError):
    """A decision arrived for a run that does not own the thread's paused checkpoint."""


class ThreadBusyError(ValueError):
    """Another run on the thread is still waiting for a refund decision."""

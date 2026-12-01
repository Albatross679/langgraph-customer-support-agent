from contextlib import asynccontextmanager


class FakeThreadLock:
    def __init__(self, held: set[str] | None = None):
        self.held = held or set()

    @asynccontextmanager
    async def hold(self, thread_id: str):
        self.held.add(thread_id)
        try:
            yield
        finally:
            self.held.discard(thread_id)

    async def is_held(self, thread_id: str) -> bool:
        return thread_id in self.held

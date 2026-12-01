class FakeLimitDB:
    def __init__(self, limit: int | None = None):
        self.limit = limit

    async def daily_run_limit(self, default: int) -> int:
        if self.limit is None:
            self.limit = default
        return self.limit

    async def set_daily_run_limit(self, limit: int) -> int:
        self.limit = limit
        return limit

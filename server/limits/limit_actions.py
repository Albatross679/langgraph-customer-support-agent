from limits.models import DailyRunLimit


# application: reading and changing the employee-controlled run limit
class LimitActions:
    def __init__(self, db, default_daily_run_limit: int):
        self.db = db
        self.default_daily_run_limit = default_daily_run_limit

    async def daily_run_limit(self) -> DailyRunLimit:
        limit = await self.db.daily_run_limit(self.default_daily_run_limit)
        return DailyRunLimit(daily_run_limit=limit)

    async def set_daily_run_limit(self, body: DailyRunLimit) -> DailyRunLimit:
        limit = await self.db.set_daily_run_limit(body.daily_run_limit)
        return DailyRunLimit(daily_run_limit=limit)

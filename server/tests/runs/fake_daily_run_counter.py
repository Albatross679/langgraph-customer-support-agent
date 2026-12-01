class FakeDailyRunCounter:
    def __init__(self):
        self.counts: dict[str, int] = {}
        self.expires: dict[str, int] = {}

    async def claim(self, key: str, limit: int, expires_in_seconds: int) -> bool:
        if self.counts.get(key, 0) >= limit:
            return False
        self.counts[key] = self.counts.get(key, 0) + 1
        self.expires.setdefault(key, expires_in_seconds)
        return True

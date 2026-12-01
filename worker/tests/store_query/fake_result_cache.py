class FakeResultCache:
    def __init__(self):
        self.values: dict[str, list[dict]] = {}

    async def get(self, key: str) -> list[dict] | None:
        return self.values.get(key)

    async def set(self, key: str, rows: list[dict]) -> None:
        self.values[key] = rows

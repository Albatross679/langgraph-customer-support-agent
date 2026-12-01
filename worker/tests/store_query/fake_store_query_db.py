class FakeStoreQueryDB:
    def __init__(self, rows: list[dict] | None = None):
        self.rows = rows if rows is not None else [{"copies_sold": 3}]
        self.queries: list[str] = []

    async def run_readonly(self, sql: str) -> list[dict]:
        self.queries.append(sql)
        return self.rows

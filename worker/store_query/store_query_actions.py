import json

from store_query.errors import UnsafeQueryError
from store_query.logic import result_cache_key, scope_to_customer, sql_problem
from store_query.models import QueryResult


# application: answering a data question with one checked, read-only query
class StoreQueryActions:
    def __init__(self, db, cache):
        self.db = db
        self.cache = cache

    async def run_query(self, sql: str, customer_id: int | None) -> QueryResult:
        """Run the model's SQL. A customer's query sees only that customer's rows."""
        problem = sql_problem(sql)
        if problem:
            raise UnsafeQueryError(problem)
        key = result_cache_key(sql, customer_id)
        rows = await self.cache.get(key)
        if rows is None:
            scoped = sql if customer_id is None else scope_to_customer(sql, customer_id)
            # Round-trip through JSON so fresh rows and cached rows have the same value types.
            rows = json.loads(json.dumps(await self.db.run_readonly(scoped), default=str))
            await self.cache.set(key, rows)
        return QueryResult(sql=sql, rows=rows)

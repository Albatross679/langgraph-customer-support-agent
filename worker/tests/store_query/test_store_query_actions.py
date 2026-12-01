from decimal import Decimal

import pytest

from store_query.errors import UnsafeQueryError
from store_query.store_query_actions import StoreQueryActions
from tests.store_query.fake_result_cache import FakeResultCache
from tests.store_query.fake_store_query_db import FakeStoreQueryDB


async def test_run_query_when_sql_is_unsafe():
    db = FakeStoreQueryDB()
    with pytest.raises(UnsafeQueryError):
        await StoreQueryActions(db, FakeResultCache()).run_query("DROP TABLE orders", None)
    assert db.queries == []


async def test_run_query_gives_fresh_and_cached_rows_the_same_types():
    db = FakeStoreQueryDB([{"revenue": Decimal("12.50")}])
    actions = StoreQueryActions(db, FakeResultCache())
    fresh = await actions.run_query("SELECT sum(price_cents) AS revenue FROM products", None)
    cached = await actions.run_query("SELECT sum(price_cents) AS revenue FROM products", None)
    assert fresh.rows == cached.rows == [{"revenue": "12.50"}]
    assert len(db.queries) == 1

import psycopg
import pytest

from store_query.store_query_db import StoreQueryDB


async def test_run_readonly(test_pool):
    rows = await StoreQueryDB(test_pool).run_readonly("SELECT count(*) AS orders FROM orders")
    assert rows == [{"orders": 6}]


async def test_run_readonly_when_sql_writes(test_pool):
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        await StoreQueryDB(test_pool).run_readonly("UPDATE orders SET quantity = 9")


async def test_run_readonly_when_table_is_not_granted(test_pool):
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        await StoreQueryDB(test_pool).run_readonly("SELECT * FROM refund_decisions")

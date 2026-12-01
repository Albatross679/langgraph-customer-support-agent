import pytest

from store_query.logic import result_cache_key, scope_to_customer, sql_problem

REFUSED = [
    {"name": "write", "sql": "DELETE FROM orders", "problem": "Only SELECT queries are permitted"},
    {
        "name": "two statements",
        "sql": "SELECT 1 FROM orders; SELECT 2 FROM orders",
        "problem": "Only SELECT queries are permitted",
    },
    {
        "name": "embeddings table",
        "sql": "SELECT * FROM help_document_embeddings",
        "problem": "Query must reference only business tables",
    },
    {
        "name": "file read",
        "sql": "SELECT pg_read_file('/etc/passwd') FROM orders LIMIT 1",
        "problem": "Query contains a function that is not permitted",
    },
    {
        "name": "schema-qualified function",
        "sql": "SELECT public.count(*) FROM orders",
        "problem": "Schema-qualified functions are not permitted",
    },
    {
        "name": "catalog join",
        "sql": "SELECT p.* FROM orders o, pg_catalog.pg_tables p",
        "problem": "Query must reference only business tables",
    },
    {
        "name": "catalog subquery",
        "sql": "SELECT * FROM orders WHERE product_id IN (SELECT oid FROM pg_catalog.pg_class)",
        "problem": "Query must reference only business tables",
    },
    {"name": "not SQL", "sql": "SELECT FROM WHERE (", "problem": "SQL could not be parsed"},
]
ALLOWED = [
    "SELECT title, format FROM products",
    "SELECT COUNT(*) FROM orders",
    "WITH recent AS (SELECT * FROM orders) SELECT COUNT(*) FROM recent",
    "SELECT COUNT(*) FROM orders WHERE ordered_at >= date_trunc('month', current_date) "
    "- INTERVAL '1 month' AND ordered_at < date_trunc('month', current_date)",
    "SELECT sum(o.quantity * p.price_cents) FROM orders o JOIN products p ON p.id = o.product_id",
]


@pytest.mark.parametrize("case", REFUSED, ids=lambda case: case["name"])
def test_sql_problem_when_query_is_refused(case):
    assert sql_problem(case["sql"]) == case["problem"]


@pytest.mark.parametrize("sql", ALLOWED)
def test_sql_problem_when_query_is_allowed(sql):
    assert sql_problem(sql) is None


def test_scope_to_customer_wraps_each_customer_owned_table():
    scoped = scope_to_customer(
        "SELECT c.email, COUNT(*) FROM customers c JOIN orders o ON o.customer_id = c.id "
        "JOIN products p ON p.id = o.product_id GROUP BY c.email",
        7,
    )
    assert "FROM (SELECT * FROM customers WHERE id = 7) AS c" in scoped
    assert "JOIN (SELECT * FROM orders WHERE customer_id = 7) AS o" in scoped
    assert "JOIN products AS p" in scoped


def test_result_cache_key_separates_customers_and_employees():
    keys = {result_cache_key("SELECT 1", customer_id) for customer_id in (None, 1, 2)}
    assert len(keys) == 3

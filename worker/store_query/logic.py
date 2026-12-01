"""Rules for SQL the model writes. Only one read-only query over the business tables passes."""

import hashlib

from sqlglot import exp, parse
from sqlglot.errors import ParseError
from sqlglot.optimizer.scope import traverse_scope

ALLOWED_TABLES = {"customers", "products", "orders"}
ALLOWED_FUNCTIONS = {
    "avg",
    "coalesce",
    "count",
    "current_date",
    "date_trunc",
    "extract",
    "lower",
    "max",
    "min",
    "round",
    "sum",
    "timestamp_trunc",
    "upper",
}
# A customer may see only their own rows of these tables.
CUSTOMER_SCOPED_COLUMNS = {"customers": "id", "orders": "customer_id"}


def sql_problem(sql: str) -> str | None:
    """Return why the SQL is not allowed, or None when it is one permitted SELECT."""
    try:
        statements = parse(sql.strip(), read="postgres")
    except ParseError:
        return "SQL could not be parsed"
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        return "Only SELECT queries are permitted"
    statement = statements[0]
    tables = [
        source
        for scope in traverse_scope(statement)
        for source in scope.sources.values()
        if isinstance(source, exp.Table)
    ]
    if not tables or any(
        table.catalog or table.db or table.name.lower() not in ALLOWED_TABLES for table in tables
    ):
        return "Query must reference only business tables"
    if any(isinstance(dot.expression, exp.Func) for dot in statement.find_all(exp.Dot)):
        return "Schema-qualified functions are not permitted"
    if not called_function_names(statement).issubset(ALLOWED_FUNCTIONS):
        return "Query contains a function that is not permitted"
    return None


def scope_to_customer(sql: str, customer_id: int) -> str:
    """Replace each customer-owned table with a subquery holding only that customer's rows."""
    statement = parse(sql.strip(), read="postgres")[0]
    for table in list(statement.find_all(exp.Table)):
        column = CUSTOMER_SCOPED_COLUMNS.get(table.name.lower())
        if column is None:
            continue
        alias = table.alias_or_name
        source = table.copy()
        source.set("alias", None)
        restricted = (
            exp.select("*")
            .from_(source)
            .where(exp.column(column).eq(exp.Literal.number(customer_id)))
            .subquery(alias)
        )
        table.replace(restricted)
    return statement.sql(dialect="postgres")


def called_function_names(statement: exp.Query) -> set[str]:
    names: set[str] = set()
    for function in statement.find_all(exp.Func):
        name = function_name(function)
        # sqlglot also models operators such as + as Func. Only count written calls like name(.
        if isinstance(function, exp.CurrentDate) or function.sql().lower().lstrip().startswith(
            f"{name}("
        ):
            names.add(name)
    return names


def function_name(function: exp.Func) -> str:
    if isinstance(function, exp.Anonymous):
        return function.name.lower()
    return function.sql_name().lower()


def result_cache_key(sql: str, customer_id: int | None) -> str:
    scope = f"customer:{customer_id}" if customer_id is not None else "employee"
    return f"tool:sql:{scope}:" + hashlib.sha256(sql.encode()).hexdigest()

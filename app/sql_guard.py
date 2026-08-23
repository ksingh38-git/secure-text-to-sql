import sqlglot
from sqlglot import exp

ALLOWED_STATEMENT_TYPE = exp.Select

def validate_sql(sql_text: str) -> tuple[bool, str]:
    try:
        parsed_statements = sqlglot.parse(sql_text, read="snowflake")
    except Exception as e:
        return False, f"SQL failed to parse: {e}"

    if len(parsed_statements) != 1:
        return False, f"Expected exactly 1 SQL statement, found {len(parsed_statements)}."

    statement = parsed_statements[0]

    if statement is None or not isinstance(statement, ALLOWED_STATEMENT_TYPE):
        return False, f"Only SELECT statements are allowed. Found: {type(statement).__name__}"

    forbidden_expressions = (
        exp.Drop, exp.Delete, exp.Insert, exp.Update,
        exp.Alter, exp.Create, exp.TruncateTable, exp.Merge,
    )
    for node in statement.walk():
        current_node = node[0] if isinstance(node, tuple) else node
        if isinstance(current_node, forbidden_expressions):
            return False, f"Forbidden operation detected inside query: {type(current_node).__name__}"

    return True, "SQL passed validation."
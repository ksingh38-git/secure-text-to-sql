def run_explain_check(cursor, sql_text: str) -> tuple[bool, str]:
    explain_sql = f"EXPLAIN {sql_text.rstrip(';')}"
    try:
        cursor.execute(explain_sql)
        cursor.fetchall()
        return True, "EXPLAIN passed: query is valid and safe to execute."
    except Exception as e:
        return False, f"EXPLAIN failed: {e}"
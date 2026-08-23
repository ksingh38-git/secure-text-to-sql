from sql_guard import validate_sql

test_cases = [
    "SELECT * FROM CUSTOMERS WHERE IS_ACTIVE_FLAG = TRUE;",
    "DROP TABLE CUSTOMERS;",
    "SELECT 1; DROP TABLE CUSTOMERS;",
    "DELETE FROM ORDERS WHERE ORDER_ID = 1;",
    "SELECT c.CUST_FIRST_NAME FROM CUSTOMERS c JOIN ORDERS o ON c.CUSTOMER_ID = o.CUSTOMER_ID;",
    "UPDATE CUSTOMERS SET IS_ACTIVE_FLAG = FALSE;",
    "WITH x AS (DELETE FROM ORDERS RETURNING *) SELECT * FROM x;",
]

for sql in test_cases:
    is_valid, message = validate_sql(sql)
    status = "ALLOWED" if is_valid else "BLOCKED"
    print(f"[{status}] {sql}\n   -> {message}\n")
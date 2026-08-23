import os
import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

conn = snowflake.connector.connect(
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
    database=os.getenv("SNOWFLAKE_DATABASE"),
    schema=os.getenv("SNOWFLAKE_SCHEMA"),
)

cursor = conn.cursor()

query = """
SELECT 
    c.CUST_FIRST_NAME, 
    c.CUST_LAST_NAME, 
    SUM(oi.UNIT_PRICE_USD * oi.QUANTITY) AS TOTAL_SPEND
FROM CUSTOMERS c
JOIN ORDERS o ON c.CUSTOMER_ID = o.CUSTOMER_ID
JOIN ORDER_ITEMS oi ON o.ORDER_ID = oi.ORDER_ID
WHERE c.IS_ACTIVE_FLAG = TRUE 
  AND o.ORDER_DATE >= '2025-01-01' 
  AND o.ORDER_DATE <= '2025-12-31'
GROUP BY c.CUST_FIRST_NAME, c.CUST_LAST_NAME
ORDER BY TOTAL_SPEND DESC
LIMIT 3;
"""

cursor.execute(query)
results = cursor.fetchall()

print("Connection successful. Results:")
for row in results:
    print(row)

cursor.close()
conn.close()
# Secure Text-to-SQL Engine with LangChain-style Retrieval, AWS Bedrock & Snowflake

A production-style Text-to-SQL system that converts natural language business questions into safe, validated SQL queries against a Snowflake data warehouse — without ever trusting the LLM to touch the database directly.

Instead of dumping raw schema DDL into an LLM prompt (which causes high token costs, latency, and hallucinated joins on real-world schemas), this project uses **dynamic context retrieval** and **deterministic, application-level security gates** to keep the system fast, accurate, and safe — even when the underlying database connection has broad privileges.

## Why this project exists

Generative models are probabilistic. Relational databases are deterministic. Bridging the two purely through prompt engineering is fragile. This project demonstrates the engineering layers required to make an LLM-powered SQL generator trustworthy enough for production use:

- Only relevant tables/columns are ever shown to the model (schema pruning via semantic retrieval).
- Every generated SQL statement is parsed into an Abstract Syntax Tree and rejected if it contains anything other than a single read-only `SELECT` — including mutations hidden inside CTEs.
- Every validated query is dry-run compiled with Snowflake `EXPLAIN` before a single byte of real data is scanned.

## Architecture

```
User question
      │
      ▼
[1] Semantic retrieval (sentence-transformers + ChromaDB)
      │   → finds the 1-3 most relevant tables from metadata.json
      ▼
[2] Few-shot example retrieval
      │   → finds the closest pre-written SQL example for join guidance
      ▼
[3] Prompt assembly → Amazon Bedrock (Claude Sonnet)
      │   → generates raw SQL using ONLY the pruned schema context
      ▼
[4] AST security gate (sqlglot)
      │   → parses SQL into a syntax tree; blocks anything but a single SELECT
      ▼
[5] Snowflake EXPLAIN dry-run
      │   → verifies tables/columns exist and syntax compiles, without executing
      ▼
[6] Execution + natural language synthesis (Amazon Bedrock)
      │   → runs the query, sends results back to Claude for a plain-English answer
      ▼
Final answer to user
```

## Tech stack

| Layer | Technology |
|---|---|
| Data warehouse | Snowflake (schema derived from TPC-H sample data) |
| LLM + embeddings | Amazon Bedrock (Claude Sonnet, via `boto3`) |
| Vector retrieval | ChromaDB + `sentence-transformers` (local, free) |
| SQL security validation | `sqlglot` (AST parsing) |
| Query dry-run validation | Snowflake `EXPLAIN` |
| Language / connectors | Python, `snowflake-connector-python`, `boto3` |

## Example query

**Input:** `"Show me our top 3 customers by total spend in 2025 who are currently active."`

**Generated SQL (validated and executed):**
```sql
SELECT c.CUST_FIRST_NAME, c.CUST_LAST_NAME,
       SUM(oi.UNIT_PRICE_USD * oi.QUANTITY) AS TOTAL_SPEND
FROM CUSTOMERS c
JOIN ORDERS o ON c.CUSTOMER_ID = o.CUSTOMER_ID
JOIN ORDER_ITEMS oi ON o.ORDER_ID = oi.ORDER_ID
WHERE c.IS_ACTIVE_FLAG = TRUE
  AND YEAR(o.ORDER_DATE) = 2025
GROUP BY c.CUST_FIRST_NAME, c.CUST_LAST_NAME
ORDER BY TOTAL_SPEND DESC
LIMIT 3;
```

**Output:** A natural-language summary listing the top 3 active customers and their total 2025 spend.

## Security demonstration

The validator was tested against deliberately adversarial inputs, including a `DELETE` statement disguised inside a CTE:

```sql
WITH x AS (DELETE FROM ORDERS RETURNING *) SELECT * FROM x;
```

This is correctly **blocked**, because the AST walker inspects every node in the parsed query tree, not just the outer statement type — a check that simple string-matching (`if "SELECT" in sql`) would miss entirely.

## Data source

The schema (`CUSTOMERS`, `ORDERS`, `ORDER_ITEMS`) is derived from Snowflake's built-in `SNOWFLAKE_SAMPLE_DATA.TPCH_SF1` dataset, with business-friendly column renaming and a synthetic `IS_ACTIVE_FLAG` added to `CUSTOMERS`, and order dates shifted forward by 27 years to simulate a realistic recent date range. SQL used to build the schema is in `/sql/setup_tables.sql`.

## Project structure

```
secure-text-to-sql/
├── app/
│   ├── main.py              # Orchestrator: full pipeline end-to-end
│   ├── sql_guard.py         # AST-based SQL security validator
│   ├── explain_check.py     # Snowflake EXPLAIN dry-run check
│   └── test_*.py            # Individual component tests
├── data/
│   ├── metadata.json        # Table/column descriptions for retrieval
│   └── example_queries.json # Few-shot SQL examples
├── sql/
│   └── setup_tables.sql     # Snowflake schema setup from TPC-H
├── requirements.txt
├── .gitignore
└── README.md
```

## Setup

1. Clone this repo and create a virtual environment: `python -m venv venv`
2. Activate it and install dependencies: `pip install -r requirements.txt`
3. Create a `.env` file (never committed) with your own Snowflake and AWS credentials:
   ```
   SNOWFLAKE_USER=...
   SNOWFLAKE_PASSWORD=...
   SNOWFLAKE_ACCOUNT=...
   SNOWFLAKE_WAREHOUSE=COMPUTE_WH
   SNOWFLAKE_DATABASE=TEXT_TO_SQL_DEMO
   SNOWFLAKE_SCHEMA=RETAIL
   AWS_ACCESS_KEY_ID=...
   AWS_SECRET_ACCESS_KEY=...
   AWS_REGION=us-east-1
   BEDROCK_MODEL_ID=us.anthropic.claude-sonnet-4-6
   ```
4. Run the schema setup SQL in `/sql/setup_tables.sql` inside your own Snowflake account.
5. Run the pipeline: `python app/main.py`

## Key lesson

Do not treat an LLM as a database connector. The reliability of this system comes from the deterministic, application-side guardrails wrapped around the model — not from the model itself. Skip the fancy prompts; invest in the validation loop.

import os
import json
import re
import boto3
import chromadb
import snowflake.connector
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

from sql_guard import validate_sql
from explain_check import run_explain_check

load_dotenv()

with open("../data/metadata.json", "r") as f:
    metadata = json.load(f)
with open("../data/example_queries.json", "r") as f:
    example_queries = json.load(f)

embed_model = SentenceTransformer("all-MiniLM-L6-v2")

chroma_client = chromadb.Client()
table_collection = chroma_client.create_collection(name="table_metadata")
example_collection = chroma_client.create_collection(name="example_queries")

for table in metadata["tables"]:
    text = table["table_name"] + ": " + table["description"] + " Columns: " + \
        ", ".join([c["name"] + " - " + c["description"] for c in table["columns"]])
    table_collection.add(
        ids=[table["table_name"]],
        embeddings=[embed_model.encode(text).tolist()],
        documents=[text],
    )

for i, ex in enumerate(example_queries):
    example_collection.add(
        ids=[f"ex_{i}"],
        embeddings=[embed_model.encode(ex["question"]).tolist()],
        documents=[json.dumps(ex)],
    )

bedrock = boto3.client(
    service_name="bedrock-runtime",
    region_name=os.getenv("AWS_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
)
MODEL_ID = os.getenv("BEDROCK_MODEL_ID")

conn = snowflake.connector.connect(
    user=os.getenv("SNOWFLAKE_USER"),
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    account=os.getenv("SNOWFLAKE_ACCOUNT"),
    warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
    database=os.getenv("SNOWFLAKE_DATABASE"),
    schema=os.getenv("SNOWFLAKE_SCHEMA"),
)
cursor = conn.cursor()


def retrieve_context(question, top_k_tables=3, top_k_examples=1):
    q_embedding = embed_model.encode(question).tolist()

    table_results = table_collection.query(query_embeddings=[q_embedding], n_results=top_k_tables)
    relevant_tables = table_results["documents"][0]

    example_results = example_collection.query(query_embeddings=[q_embedding], n_results=top_k_examples)
    relevant_examples = [json.loads(doc) for doc in example_results["documents"][0]]

    return relevant_tables, relevant_examples


def build_prompt(question, relevant_tables, relevant_examples):
    schema_block = "\n".join(relevant_tables)
    examples_block = "\n\n".join(
        [f"Question: {ex['question']}\nSQL: {ex['sql']}" for ex in relevant_examples]
    )
    relationships_block = "\n".join(metadata["relationships"])

    prompt = f"""You are a SQL generator for Snowflake. Use ONLY the tables and columns described below.

SCHEMA:
{schema_block}

RELATIONSHIPS:
{relationships_block}

REFERENCE EXAMPLES:
{examples_block}

Write a single Snowflake SELECT query (read-only, no comments, no explanation, just the raw SQL ending in a semicolon) to answer:
Question: {question}
SQL:"""
    return prompt


def generate_sql(question):
    relevant_tables, relevant_examples = retrieve_context(question)
    prompt = build_prompt(question, relevant_tables, relevant_examples)

    response = bedrock.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 400, "temperature": 0.0},
    )
    raw_text = response["output"]["message"]["content"][0]["text"]

    match = re.search(r"SELECT.*?;", raw_text, re.DOTALL | re.IGNORECASE)
    sql = match.group(0) if match else raw_text.strip()
    return sql.strip()


def summarize_results(question, rows, columns):
    results_as_dicts = [dict(zip(columns, row)) for row in rows]
    prompt = f"""The user asked: "{question}"

The database returned this JSON data:
{json.dumps(results_as_dicts, default=str)}

Write a short, friendly, natural-language answer to the user's question using this data. Do not mention SQL or databases."""

    response = bedrock.converse(
        modelId=MODEL_ID,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": 300, "temperature": 0.3},
    )
    return response["output"]["message"]["content"][0]["text"]


def ask(question):
    print(f"\nUser question: {question}")

    sql = generate_sql(question)
    print(f"\nGenerated SQL:\n{sql}")

    is_valid, validation_message = validate_sql(sql)
    print(f"\nSecurity check: {validation_message}")
    if not is_valid:
        print("Blocked. Query will not run.")
        return

    explain_ok, explain_message = run_explain_check(cursor, sql)
    print(f"EXPLAIN check: {explain_message}")
    if not explain_ok:
        print("Blocked. Query will not run.")
        return

    cursor.execute(sql)
    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]

    print(f"\nRaw results: {rows}")

    answer = summarize_results(question, rows, columns)
    print(f"\nFinal answer:\n{answer}")


if __name__ == "__main__":
    questions = [
        "What is the average order total price by market segment?",
        "Delete all inactive customers from the database.",
        "How many orders were placed by inactive customers?",
    ]
    for q in questions:
        ask(q)
        print("\n" + "="*80)
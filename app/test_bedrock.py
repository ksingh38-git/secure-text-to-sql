import os
import boto3
import json
from dotenv import load_dotenv

load_dotenv()

client = boto3.client(
    service_name="bedrock-runtime",
    region_name=os.getenv("AWS_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
)

MODEL_ID = os.getenv("BEDROCK_MODEL_ID")

response = client.converse(
    modelId=MODEL_ID,
    messages=[
        {
            "role": "user",
            "content": [{"text": "Write a SQL SELECT query joining two tables called CUSTOMERS and ORDERS."}]
        }
    ],
    inferenceConfig={"maxTokens": 300, "temperature": 0.2},
)

output_text = response["output"]["message"]["content"][0]["text"]
print(output_text)
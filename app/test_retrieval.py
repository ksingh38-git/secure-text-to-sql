import json
import chromadb
from sentence_transformers import SentenceTransformer

with open("../data/metadata.json", "r") as f:
    metadata = json.load(f)

model = SentenceTransformer("all-MiniLM-L6-v2")

client = chromadb.Client()
collection = client.create_collection(name="table_metadata")

for table in metadata["tables"]:
    text_to_embed = table["table_name"] + ": " + table["description"] + " Columns: " + \
        ", ".join([c["name"] + " - " + c["description"] for c in table["columns"]])
    embedding = model.encode(text_to_embed).tolist()
    collection.add(
        ids=[table["table_name"]],
        embeddings=[embedding],
        documents=[text_to_embed],
    )

user_question = "Show me our top 3 customers by total spend in 2025 who are currently active."
query_embedding = model.encode(user_question).tolist()

results = collection.query(query_embeddings=[query_embedding], n_results=3)

print("User question:", user_question)
print("\nTop matching tables:")
for doc_id, distance in zip(results["ids"][0], results["distances"][0]):
    print(f"  {doc_id}  (distance: {distance:.4f})")
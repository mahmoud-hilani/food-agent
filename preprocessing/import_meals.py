import pandas as pd
import meilisearch
import time

# ── Configuration ──────────────────────────────────────────────
MEILISEARCH_URL = "http://localhost:7700"
MEILISEARCH_API_KEY = None  # No API key configured
CSV_PATH = r"C:\Users\mahmo\Project\food agent\mcp\meals_meilisearch_ready.csv"
INDEX_UID = "meals"
BATCH_SIZE = 500
# ───────────────────────────────────────────────────────────────

def import_meals():
    # 1. Read CSV
    print("📂 Reading CSV file...")
    df = pd.read_csv(CSV_PATH)
    print(f"   ✅ Loaded {len(df)} rows, {len(df.columns)} columns")

    # 2. Clean Image_URL (replace HTML encoding)
    if "Image_URL" in df.columns:
        df["Image_URL"] = df["Image_URL"].str.replace("&amp;", "&", regex=False)
        print("   ✅ Cleaned Image_URL encoding")

    # 3. Drop rows with missing id
    before = len(df)
    df = df.dropna(subset=["id"])
    dropped = before - len(df)
    if dropped:
        print(f"   ⚠️  Dropped {dropped} rows with missing id")

    # 4. Convert to list of dicts
    # Replace NaN values with None to ensure valid JSON serialization for Meilisearch
    df = df.where(pd.notnull(df), None)
    documents = df.to_dict(orient="records")

    # 5. Connect to Meilisearch
    print(f"\n🔗 Connecting to Meilisearch at {MEILISEARCH_URL}...")
    client = meilisearch.Client(MEILISEARCH_URL, MEILISEARCH_API_KEY)

    # Check health
    health = client.health()
    print(f"   ✅ Meilisearch status: {health['status']}")

    # 6. Get or create index
    index = client.index(INDEX_UID)

    # 7. Import in batches
    print(f"\n📤 Importing {len(documents)} documents in batches of {BATCH_SIZE}...")
    task_uids = []

    for i in range(0, len(documents), BATCH_SIZE):
        batch = documents[i:i + BATCH_SIZE]
        result = index.add_documents(batch, primary_key="id")
        task_uids.append(result.task_uid)
        print(f"   Batch {i // BATCH_SIZE + 1}: {len(batch)} docs → Task UID: {result.task_uid}")

    # 8. Wait for last task to complete
    print(f"\n⏳ Waiting for indexing to complete...")
    last_task = client.wait_for_task(task_uids[-1], timeout_in_ms=60000)
    print(f"   ✅ Status: {last_task.status}")

    print(f"\n🎉 Done! {len(documents)} documents imported to index '{INDEX_UID}'")
    print(f"   Task UIDs: {task_uids}")


if __name__ == "__main__":
    import_meals()

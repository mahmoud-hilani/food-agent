"""
download_model.py
-----------------
Downloads the HuggingFace model that Meilisearch uses for embeddings
on the Windows HOST (not inside Docker), then the docker-compose.yml
mounts the cache folder so the container never needs to re-download.

Run once:
    pip install huggingface_hub
    python download_model.py
"""

import os
from pathlib import Path
from huggingface_hub import snapshot_download

# ── Config ────────────────────────────────────────────────────────────────────
# Meilisearch's built-in "huggingFace" source defaults to this model.
# Change to match whatever model name you set in your embedder settings.
MODEL_ID = "BAAI/bge-base-en-v1.5"

# This folder will be mounted into the container as /root/.cache/huggingface
CACHE_DIR = Path(__file__).parent / "hf_cache"
CACHE_DIR.mkdir(exist_ok=True)

# ── Download ──────────────────────────────────────────────────────────────────
print(f"Downloading '{MODEL_ID}' → {CACHE_DIR}")
print("This may take a few minutes (model is ~400 MB)...\n")

snapshot_download(
    repo_id=MODEL_ID,
    cache_dir=str(CACHE_DIR),
    # Only grab the files Meilisearch actually needs (skip pytorch weights)
    ignore_patterns=["*.msgpack", "flax_model*", "tf_model*", "rust_model*"],
)

print(f"\n✅  Model downloaded successfully to:\n    {CACHE_DIR}")
print("\nNext steps:")
print("  1. docker compose down")
print("  2. docker compose up -d")
print("  Meilisearch will now load the model from the local cache.")

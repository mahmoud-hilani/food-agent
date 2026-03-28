"""Quick test for Gemini API and Meilisearch separately."""
import os
from dotenv import load_dotenv
load_dotenv()

# ---- Test 1: Gemini API ----
print("=" * 50)
print("TEST 1: Google Gemini API")
print("=" * 50)
api_key = os.getenv("GOOGLE_API_KEY", "").strip()
if not api_key or api_key == "YOUR_GOOGLE_API_KEY_HERE":
    print("[FAIL] GOOGLE_API_KEY not set in .env")
else:
    print(f"[OK] Key found: {api_key[:10]}...")
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents="Reply with exactly: GEMINI_OK",
        )
        print(f"[OK] Gemini API works! Response: {response.text.strip()}")
    except Exception as e:
        print(f"[FAIL] Gemini API error: {e}")

# ---- Test 2: Meilisearch ----
print()
print("=" * 50)
print("TEST 2: Meilisearch Server")
print("=" * 50)
host = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
meili_key = os.getenv("MEILI_API_KEY", "")
print(f"Host: {host}")
print(f"API Key: {'(set)' if meili_key else '(empty)'}")

import urllib.request
import urllib.error
import json

# Health check
try:
    req = urllib.request.Request(f"{host}/health")
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode())
        if data.get("status") == "available":
            print(f"[OK] Meilisearch is running!")
        else:
            print(f"[WARN] Unexpected response: {data}")
except urllib.error.URLError as e:
    print(f"[FAIL] Cannot reach Meilisearch at {host}")
    print(f"       Error: {e.reason}")
    print(f"       -> Is Meilisearch running? Start it with: meilisearch")
except Exception as e:
    print(f"[FAIL] Error: {e}")

# Version check (tests auth)
try:
    req = urllib.request.Request(f"{host}/version")
    if meili_key:
        req.add_header("Authorization", f"Bearer {meili_key}")
    with urllib.request.urlopen(req, timeout=5) as resp:
        data = json.loads(resp.read().decode())
        print(f"[OK] Meilisearch version: {data.get('pkgVersion')}")
except urllib.error.HTTPError as e:
    if e.code == 401:
        print(f"[FAIL] API key is invalid (401 Unauthorized)")
    else:
        print(f"[FAIL] HTTP {e.code}: {e.reason}")
except Exception:
    pass  # Already reported above

print()
print("=" * 50)
print("DONE")
print("=" * 50)

"""
Test script to verify all connections and API keys for the Meilisearch MCP Agent.

Usage:
    python test_connection.py
"""

import os
import sys
import asyncio
import subprocess

from dotenv import load_dotenv

load_dotenv()

# ─── Colors for terminal output ───
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
RESET = "\033[0m"
BOLD = "\033[1m"


def header(title):
    print(f"\n{BOLD}{CYAN}{'─' * 50}")
    print(f"  {title}")
    print(f"{'─' * 50}{RESET}\n")


def ok(msg):
    print(f"  {GREEN}✅ {msg}{RESET}")


def fail(msg):
    print(f"  {RED}❌ {msg}{RESET}")


def warn(msg):
    print(f"  {YELLOW}⚠️  {msg}{RESET}")


def info(msg):
    print(f"  {CYAN}ℹ️  {msg}{RESET}")


# ──────────────────────────────────────────────
# Test 1: Check .env file and required variables
# ──────────────────────────────────────────────
def test_env_variables():
    header("1. Environment Variables")

    env_path = os.path.join(os.path.dirname(__file__), ".env")
    if os.path.exists(env_path):
        ok(f".env file found at: {env_path}")
    else:
        fail(".env file not found!")
        return False

    all_ok = True

    # Google API Key
    google_key = os.getenv("GOOGLE_API_KEY", "")
    if not google_key or google_key == "YOUR_GOOGLE_API_KEY_HERE":
        fail("GOOGLE_API_KEY is not set (still placeholder or empty)")
        info("Get your key from: https://aistudio.google.com/apikey")
        all_ok = False
    else:
        ok(f"GOOGLE_API_KEY is set (starts with: {google_key[:8]}...)")

    # Meilisearch Host
    meili_host = os.getenv("MEILI_HOST", "")
    if meili_host:
        ok(f"MEILI_HOST = {meili_host}")
    else:
        warn("MEILI_HOST is not set, will default to http://127.0.0.1:7700")

    # Meilisearch API Key
    meili_key = os.getenv("MEILI_API_KEY", "")
    if meili_key:
        ok(f"MEILI_API_KEY is set (starts with: {meili_key[:8]}...)")
    else:
        warn("MEILI_API_KEY is empty (OK if your Meilisearch has no master key)")

    return all_ok


# ──────────────────────────────────────────────
# Test 2: Check Meilisearch server is reachable
# ──────────────────────────────────────────────
def test_meilisearch_connection():
    header("2. Meilisearch Server Connection")

    import urllib.request
    import urllib.error
    import json

    host = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
    api_key = os.getenv("MEILI_API_KEY", "")

    # Test health endpoint (no auth required)
    health_url = f"{host}/health"
    info(f"Checking health at: {health_url}")
    try:
        req = urllib.request.Request(health_url)
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            if data.get("status") == "available":
                ok("Meilisearch is running and healthy!")
            else:
                warn(f"Unexpected health response: {data}")
    except urllib.error.URLError as e:
        fail(f"Cannot reach Meilisearch at {host}")
        fail(f"Error: {e}")
        info("Make sure Meilisearch is running. Start it with:")
        info("  meilisearch  (or check your Docker container)")
        return False
    except Exception as e:
        fail(f"Unexpected error: {e}")
        return False

    # Test version endpoint (uses auth if key is set)
    version_url = f"{host}/version"
    info(f"Checking version at: {version_url}")
    try:
        req = urllib.request.Request(version_url)
        if api_key:
            req.add_header("Authorization", f"Bearer {api_key}")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            ok(f"Meilisearch version: {data.get('pkgVersion', 'unknown')}")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            fail("MEILI_API_KEY is invalid or missing (got 401 Unauthorized)")
            info("Set the correct master key or API key in your .env file")
            return False
        else:
            fail(f"HTTP error {e.code}: {e.reason}")
            return False

    # Test listing indexes
    indexes_url = f"{host}/indexes"
    info(f"Listing indexes at: {indexes_url}")
    try:
        req = urllib.request.Request(indexes_url)
        if api_key:
            req.add_header("Authorization", f"Bearer {api_key}")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            results = data.get("results", [])
            if results:
                ok(f"Found {len(results)} index(es):")
                for idx in results:
                    print(f"       - {idx.get('uid')} ({idx.get('numberOfDocuments', '?')} docs)")
            else:
                warn("No indexes found (that's OK if you haven't created any yet)")
    except urllib.error.HTTPError as e:
        if e.code == 401:
            fail("API key doesn't have permission to list indexes")
            return False
        else:
            warn(f"Could not list indexes: HTTP {e.code}")

    return True


# ──────────────────────────────────────────────
# Test 3: Check Google Gemini API Key
# ──────────────────────────────────────────────
def test_google_api_key():
    header("3. Google Gemini API Key")

    api_key = os.getenv("GOOGLE_API_KEY", "")
    if not api_key or api_key == "YOUR_GOOGLE_API_KEY_HERE":
        fail("GOOGLE_API_KEY is not configured — skipping API test")
        return False

    try:
        import google.genai as genai

        info("Testing Gemini API with a simple request...")
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents="Say 'hello' in one word.",
        )
        ok(f"Gemini API works! Response: {response.text.strip()}")
        return True
    except ImportError:
        warn("google-genai package not installed. Install with:")
        info("  pip install google-genai")
        return False
    except Exception as e:
        fail(f"Gemini API error: {e}")
        info("Check that your GOOGLE_API_KEY is valid")
        return False


# ──────────────────────────────────────────────
# Test 4: Check MCP Server availability
# ──────────────────────────────────────────────
def test_mcp_server():
    header("4. MCP Server Availability")

    # Check for npx (TypeScript MCP server used in run_agent.py)
    info("Checking npx (for @devlimelabs/meilisearch-ts-mcp)...")
    try:
        result = subprocess.run(
            ["npx", "--version"],
            capture_output=True, text=True, timeout=10, shell=True,
        )
        if result.returncode == 0:
            ok(f"npx is available (version {result.stdout.strip()})")
        else:
            warn("npx returned a non-zero exit code")
    except FileNotFoundError:
        fail("npx not found — Node.js is required for the TS MCP server")
        info("Install Node.js from: https://nodejs.org/")
    except Exception as e:
        warn(f"Could not check npx: {e}")

    # Check for uvx (Python MCP server from your config)
    info("Checking uvx (for meilisearch-mcp Python package)...")
    try:
        result = subprocess.run(
            ["uvx", "--version"],
            capture_output=True, text=True, timeout=10, shell=True,
        )
        if result.returncode == 0:
            ok(f"uvx is available (version {result.stdout.strip()})")
        else:
            warn(f"uvx returned non-zero exit code")
    except FileNotFoundError:
        warn("uvx not found (only needed if you want the Python MCP server)")
        info("Install uv from: https://docs.astral.sh/uv/")
    except Exception as e:
        warn(f"Could not check uvx: {e}")

    return True


# ──────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────
def main():
    print(f"\n{BOLD}{CYAN}🔍 Meilisearch MCP Agent — Connection Test{RESET}")
    print(f"{CYAN}{'═' * 50}{RESET}")

    results = {}
    results["env"] = test_env_variables()
    results["meilisearch"] = test_meilisearch_connection()
    results["gemini"] = test_google_api_key()
    results["mcp"] = test_mcp_server()

    # Summary
    header("Summary")
    all_pass = True
    checks = [
        ("Environment Variables", "env"),
        ("Meilisearch Connection", "meilisearch"),
        ("Google Gemini API", "gemini"),
        ("MCP Server Tools", "mcp"),
    ]
    for label, key in checks:
        status = results.get(key, False)
        if status:
            ok(label)
        else:
            fail(label)
            all_pass = False

    if all_pass:
        print(f"\n  {GREEN}{BOLD}🎉 All checks passed! You're ready to go.{RESET}\n")
    else:
        print(f"\n  {YELLOW}{BOLD}⚠️  Some checks failed. Fix the issues above and re-run.{RESET}\n")


if __name__ == "__main__":
    main()

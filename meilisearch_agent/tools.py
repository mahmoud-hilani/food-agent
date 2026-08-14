"""
tools.py — أدوات البحث في Meilisearch للـ Agent
تستخدم نفس منطق MeilisearchClient مباشرةً بدون MCP.
"""

import os
import logging
from typing import Optional

import meilisearch

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# Lazy client — created on first use so that
# load_dotenv() in agent.py always runs first.
# ──────────────────────────────────────────────
_client: meilisearch.Client | None = None


def _get_client() -> meilisearch.Client:
    """Return (and cache) the Meilisearch client."""
    global _client
    if _client is None:
        host = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
        # Pass None (not empty string) when no key is configured,
        # otherwise Meilisearch rejects the empty string as invalid.
        api_key = os.getenv("MEILI_API_KEY") or None
        _client = meilisearch.Client(host, api_key)
    return _client


# ──────────────────────────────────────────────
# Health Check — يُستدعى عند بدء تشغيل الـ Agent
# ──────────────────────────────────────────────
def check_health() -> None:
    """
    Run a Meilisearch health check on startup and print the result.
    Called once from agent.py after load_dotenv().
    """
    host = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
    print(f"\n{'─'*50}")
    print(f"  🔍 Meilisearch Health Check")
    print(f"  Host : {host}")
    try:
        client = _get_client()
        health = client.health()
        status = health.get("status", "unknown")

        if status == "available":
            print(f"  Status : ✅ {status}")
        else:
            print(f"  Status : ⚠️  {status}")

        # عرض الـ indexes المتاحة
        try:
            indexes = client.get_indexes()
            index_names = [idx.uid for idx in indexes.get("results", [])]
            print(f"  Indexes: {index_names if index_names else '(none)'}")
        except Exception:
            print("  Indexes: (could not retrieve)")

    except Exception as e:
        print(f"  Status : ❌ FAILED — {e}")
    print(f"{'─'*50}\n")


# ──────────────────────────────────────────────
# Tool الرئيسية: search_meals
# ──────────────────────────────────────────────
def search_meals(
    query: str,
    index_uid: Optional[str] = None,
    limit: int = 5,
    offset: int = 0,
    filter: Optional[str] = None,
    sort: Optional[str] = None,
) -> dict:
    """
    Search for meals/food items in Meilisearch.

    Use this tool whenever the user asks about food, meals, restaurants, or prices.
    Supports hybrid semantic + keyword search automatically.

    Args:
        query: The search term (e.g. "shawarma", "burger", "pizza").
        index_uid: (optional) Name of a specific Meilisearch index to search in.
                   Leave empty to search across all available indexes.
        limit: Maximum number of results to return. Default is 5.
        offset: Number of results to skip (for pagination). Default is 0.
        filter: A Meilisearch filter expression.
                Filterable fields: category_ar, category_en, price, rating (Bayesian), average_rating, restaurant_id, _geo.
                Examples: "price <= 50 AND category_ar = 'بيتزا'", "_geoRadius(24.713, 46.675, 5000)".
        sort: Comma-separated sort expression.
              Sortable fields: price, rating, average_rating, rating_count, _geo.
              Examples: "price:asc", "rating:desc", "_geoPoint(24.713, 46.675):asc".

    Returns:
        A dict with 'results' (list of meals) and 'count'.
        Each meal has: name, price, restaurant.
    """
    try:
        # بناء معاملات البحث
        search_params: dict = {
            "limit": limit,
            "offset": offset,
            # Hybrid search: نصفه semantic ونصفه keyword
            "hybrid": {
                "semanticRatio": 0.5,
                "embedder": "e5-large",
            },
        }

        if filter:
            search_params["filter"] = filter

        if sort:
            # sort يُمرَّر كـ string — نحوّله لـ list كما يتوقع Meilisearch
            search_params["sort"] = [s.strip() for s in sort.split(",")]

        client = _get_client()

        # ── بحث في index محدد ──────────────────────────────
        if index_uid:
            raw = client.index(index_uid).search(query, search_params)
            hits = raw.get("hits", [])

        # ── بحث في كل الـ indexes ──────────────────────────
        else:
            indexes = client.get_indexes()
            hits = []
            for idx in indexes.get("results", []):
                try:
                    result = idx.search(query, search_params)
                    hits.extend(result.get("hits", []))
                except Exception as e:
                    logger.warning(f"Failed to search index {idx.uid}: {e}")

        # ── تحويل النتائج إلى صيغة مختصرة للـ LLM ──────────
        summary = [
            {
                "name": hit.get("meal_name_ar") ,
                "price":  hit.get("price"),
                "restaurant": hit.get("restaurant_name_ar") ,
            }
            for hit in hits
        ]

        logger.info(f"search_meals('{query}') → {len(summary)} results")
        return {"results": summary, "count": len(summary)}

    except Exception as e:
        logger.error(f"search_meals failed: {e}")
        return {"error": str(e), "results": [], "count": 0}

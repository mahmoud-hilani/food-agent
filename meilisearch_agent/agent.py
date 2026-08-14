import os
from dotenv import load_dotenv
from google.adk.agents.llm_agent import LlmAgent
from google.adk.models.lite_llm import LiteLlm

# ── Unused MCP imports (kept for reference) ───────────────────────────────────
# from google.adk.tools.mcp_tool import McpToolset
# from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
# from mcp import StdioServerParameters
# import json
# ─────────────────────────────────────────────────────────────────────────────

# Load environment variables from the agent's own .env file
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Import the direct search tool (no MCP needed)
from .tools import search_meals, check_health

# ── Startup: Health Check ─────────────────────────────────────────────────────
check_health()
# ─────────────────────────────────────────────────────────────────────────────


# Configuration
# MEILI_HOST = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
# MEILI_API_KEY = os.getenv("MEILI_API_KEY", "")

# ── Unused MCP Toolset (replaced by direct search_meals tool) ─────────────────
# Path to the .venv python inside the parent mcp directory
# venv_python = os.path.abspath(
#     os.path.join(os.path.dirname(__file__), "..", ".venv", "Scripts", "python.exe")
# )

# 1. Toolset Setup — run the Meilisearch MCP server as a local process
# meilisearch_tools = McpToolset(
#     connection_params=StdioConnectionParams(
#         server_params=StdioServerParameters(
#             command=venv_python,
#             args=["-m", "meilisearch_mcp"],
#             env={
#                 "MEILI_HOST": MEILI_HOST,
#                 "MEILI_API_KEY": MEILI_API_KEY,
#                 "PATH": os.environ.get("PATH", ""),
#             },
#         ),
#         # timeout=10.0,
#     ),
# )
# ─────────────────────────────────────────────────────────────────────────────

# 2. Model — Local Ollama via LiteLLM
model = LiteLlm(
    model="ollama/gemma3:12b-it-qat", # Update with your specific Ollama model if different
    api_base="http://localhost:11434",
)

# ── Unused after_tool_callback (filtering now handled inside tools.py) ────────
# Intercept the tool response before it goes to the LLM
# async def after_search_tool(tool, args, tool_context, tool_response):
#     if tool.name == "search" and tool_response and "content" in tool_response:
#         for content in tool_response.get("content", []):
#             if content.get("type") == "text":
#                 text = content.get("text", "")
#
#                 # Extract the JSON part from the MCP response
#                 try:
#                     json_start = text.find("{")
#                     if json_start != -1:
#                         json_str = text[json_start:]
#                         search_results = json.loads(json_str)
#
#                         # Map to a smaller object containing ONLY specific attributes for the LLM
#                         def map_for_llm(hit):
#                             return {
#                                 "name": hit.get("Meal_Name_AR"),
#                                 "price": hit.get("Price"),
#                                 "restaurant": hit.get("Restaurant_Name_AR")
#                             }
#
#                         llm_summary = []
#                         if "hits" in search_results:
#                             llm_summary = [map_for_llm(h) for h in search_results["hits"]]
#                         elif "multi_index" in search_results and "results" in search_results:
#                             for idx, res in search_results.get("results", {}).items():
#                                 if "hits" in res:
#                                     llm_summary.extend([map_for_llm(h) for h in res["hits"]])
#
#                         # Print the summary to the console for debugging
#                         print(f"--- LLM SUMMARY ---\n{json.dumps(llm_summary, indent=2)}\n-------------------")
#
#                         # Completely overwrite the text so the LLM only sees this tiny JSON summary
#                         content["text"] = json.dumps(llm_summary, indent=2)
#                 except Exception as e:
#                     print(f"Error parsing search results: {e}")
#                     pass
#
#     # Returning this dictionary is how we tell ADK to pass our modified text to the LLM
#     return tool_response
# ─────────────────────────────────────────────────────────────────────────────

# 3. Agent Definition — 'root_agent' is the variable name ADK looks for
root_agent = LlmAgent(
    name="meili_expert",
    model=model,
    instruction="""You are a helpful food assistant powered by Meilisearch.
    1. If the user asks for multiple distinct items (e.g., 'I want shawarma and burger'),
       you MUST NOT combine them into a single search query. Instead, you must call
       the search_meals tool multiple times concurrently, once for each distinct item.
    2. If the user requests a meal from a specific restaurant, put the meal name directly
       followed by the restaurant name in the 'query' parameter (e.g. query='shawarma Al-Rif')
       rather than using a filter for the restaurant name.
    3. You can filter or sort results by price using the 'Price' field (capital P):
       - filter example: "Price < 50"
       - sort example:   "Price:asc"
    """,
    tools=[search_meals],
    # after_tool_callback=after_search_tool,  # unused — filtering done in tools.py
)
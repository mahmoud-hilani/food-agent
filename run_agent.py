"""
Standalone runner for the Meilisearch MCP Agent.

Use this to run the agent outside of `adk web`, e.g. from the command line.

Usage:
    python run_agent.py
    python run_agent.py "search for documents about python"
"""

import os
import sys
import asyncio

from dotenv import load_dotenv
from google.genai import types
from google.adk.models.lite_llm import LiteLlm
from google.adk.agents.llm_agent import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.artifacts.in_memory_artifact_service import InMemoryArtifactService
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

# Load environment variables
load_dotenv()

# --- Configuration ---
MEILI_HOST = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
MEILI_API_KEY = os.getenv("MEILI_API_KEY", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
APP_NAME = "meilisearch_mcp_app"
USER_ID = "user_1"


async def get_agent_async():
    """Creates an ADK Agent equipped with tools from the Meilisearch MCP Server."""
    # Get absolute path to this venv's python
    venv_python = os.path.abspath(os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe"))

    toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=venv_python,
                args=[
                    "-m",
                    "meilisearch_mcp",
                ],
                env={
                    "MEILI_HOST": MEILI_HOST,
                    "MEILI_API_KEY": MEILI_API_KEY,
                    # Inherit PATH so npx/node can be found
                    "PATH": os.environ.get("PATH", ""),
                },
            ),
        ),
    )

    # Use GPT-4o via GitHub Models (OpenAI-compatible endpoint)
    github_model = LiteLlm(
        model="openai/gpt-4o",
        api_key=GITHUB_TOKEN,
        api_base="https://models.inference.ai.azure.com",
    )

    agent = LlmAgent(
        model=github_model,
        name="meilisearch_assistant",
        instruction="""You are a helpful Meilisearch assistant. You help users interact with
        their Meilisearch instance. You can search, list indices, manage documents and settings.
Present results clearly and confirm destructive operations before executing.""",
        tools=[toolset],
    )

    return agent, toolset


async def async_main():
    """Main async entry point."""
    # Get query from command line args or prompt the user
    if len(sys.argv) > 1:
        query = " ".join(sys.argv[1:])
    else:
        query = input("\n🔍 Enter your query: ").strip()
        if not query:
            print("No query provided. Exiting.")
            return

    print(f"\n[QUERY] '{query}'")
    print("[INFO] Connecting to Meilisearch MCP server...\n")

    session_service = InMemorySessionService()
    artifacts_service = InMemoryArtifactService()

    session = await session_service.create_session(
        state={},
        app_name=APP_NAME,
        user_id=USER_ID,
    )

    content = types.Content(role="user", parts=[types.Part(text=query)])

    agent, toolset = await get_agent_async()

    runner = Runner(
        app_name=APP_NAME,
        agent=agent,
        artifact_service=artifacts_service,
        session_service=session_service,
    )

    print("[AGENT] Running agent...\n" + "-" * 50)

    events_async = runner.run_async(
        session_id=session.id,
        user_id=session.user_id,
        new_message=content,
    )

    async for event in events_async:
        # Print only the final text responses from the agent
        if event.content and event.content.parts:
            for part in event.content.parts:
                if part.text:
                    print(f"\n[REPLY] {part.text}")
                elif part.function_call:
                    print(f"\n[TOOL] Calling: {part.function_call.name}")
                elif part.function_response:
                    print(f"\n[DATA] Tool response received")

    print("\n" + "-" * 50)
    print("[INFO] Closing MCP server connection...")
    await toolset.close()
    print("[OK] Done!")


if __name__ == "__main__":
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        print("\n\nInterrupted. Goodbye!")
    except Exception as e:
        print(f"\n[ERROR] {e}")
        raise

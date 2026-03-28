import os
from dotenv import load_dotenv
from google.adk.agents.llm_agent import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

# Load environment variables from the agent's own .env file
load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Configuration
MEILI_HOST = os.getenv("MEILI_HOST", "http://127.0.0.1:7700")
MEILI_API_KEY = os.getenv("MEILI_API_KEY", "")

# Path to the .venv python inside the parent mcp directory
venv_python = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", ".venv", "Scripts", "python.exe")
)

# 1. Toolset Setup — run the Meilisearch MCP server as a local process
meilisearch_tools = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=venv_python,
            args=["-m", "meilisearch_mcp"],
            env={
                "MEILI_HOST": MEILI_HOST,
                "MEILI_API_KEY": MEILI_API_KEY,
                "PATH": os.environ.get("PATH", ""),
            },
        ),
    ),
)

# 2. Model — GPT-4o via GitHub Models
model = LiteLlm(
    model="openai/gpt-4o",
    api_key=os.getenv("OPENAI_API_KEY"),
    api_base="https://models.inference.ai.azure.com",
)

# 3. Agent Definition — 'root_agent' is the variable name ADK looks for
root_agent = LlmAgent(
    name="meili_expert",
    model=model,
    instruction="""You are a helpful Meilisearch assistant that
    converts the user query into a suitable Meilisearch query.""",
    tools=[meilisearch_tools],
)
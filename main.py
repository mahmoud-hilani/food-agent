from google.adk.app import App
from meilisearch_agent.agent import root_agent

# The App object is the professional way to "check-in" your agents
app = App(
    name="meilisearch_mcp_system",
    agents=[root_agent]
)

if __name__ == "__main__":
    # This allows you to run a quick terminal test
    import asyncio
    asyncio.run(app.run_query("List my indices"))
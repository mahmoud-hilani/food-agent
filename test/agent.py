from google.adk.agents.llm_agent import Agent

root_agent = Agent(
    model='<FILL_IN_MODEL>',
    name='root_agent',
    description='A helpful assistant for user questions.',
    instruction='Answer user questions to the best of your knowledge',
)
github_model = LiteLlm(
        model="openai/gpt-4o",
        api_key=OPENAI_API_KEY,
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
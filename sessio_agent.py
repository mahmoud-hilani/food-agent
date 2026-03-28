import os
import asyncio
import streamlit as st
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

# --- Initialization ---
load_dotenv()
st.set_page_config(page_title="Meilisearch MCP Debugger", layout="wide")

# Persistent services across browser reruns
if "session_service" not in st.session_state:
    st.session_state.session_service = InMemorySessionService()
    st.session_state.artifacts_service = InMemoryArtifactService()
    st.session_state.app_name = "meilisearch_ui_app"
    st.session_state.user_id = "user_debug_1"

# Helper to get the agent (Cached to prevent reconnecting to MCP every click)
@st.cache_resource
def get_agent_resource():
    venv_python = os.path.abspath(os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe"))
    
    toolset = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=venv_python,
                args=["-m", "meilisearch_mcp"],
                env={
                    "MEILI_HOST": os.getenv("MEILI_HOST", "http://127.0.0.1:7700"),
                    "MEILI_API_KEY": os.getenv("MEILI_API_KEY", ""),
                    "PATH": os.environ.get("PATH", ""),
                },
            ),
        ),
    )
    
    model = LiteLlm(
        model="openai/gpt-4o",
        api_key=os.getenv("GITHUB_TOKEN"),
        api_base="https://models.inference.ai.azure.com",
    )
    
    agent = LlmAgent(
        model=model,
        name="meilisearch_assistant",
        instruction="You are a helpful Meilisearch assistant that convert the user query into a suitable meilisearch query",
        tools=[toolset],
    )
    return agent, toolset

# --- UI Layout ---
st.title("🔍 Meilisearch MCP Agent Debugger")

# Sidebar for Session Debugging
with st.sidebar:
    st.header("Session Debugger")
    if st.button("Clear Chat History"):
        st.session_state.messages = []
        st.rerun()
    
    # Show internal ADK session data
    st.subheader("Raw Session State")
    if "current_session_id" in st.session_state:
        st.write(f"ID: `{st.session_state.current_session_id}`")

# Initialize Chat UI State
if "messages" not in st.session_state:
    st.session_state.messages = []

# Display chat messages
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# --- Chat Logic ---
if prompt := st.chat_input("Ask Meilisearch something..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    async def run_agent_ui():
        agent, toolset = get_agent_resource()
        
        # Create or retrieve ADK session
        if "current_session_id" not in st.session_state:
            session = await st.session_state.session_service.create_session(
                state={}, app_name=st.session_state.app_name, user_id=st.session_state.user_id
            )
            st.session_state.current_session_id = session.id
        
        runner = Runner(
            app_name=st.session_state.app_name,
            agent=agent,
            artifact_service=st.session_state.artifacts_service,
            session_service=st.session_state.session_service,
        )

        with st.chat_message("assistant"):
            response_placeholder = st.empty()
            full_response = ""
            
            # Stream events for debugging
            events_async = runner.run_async(
                session_id=st.session_state.current_session_id,
                user_id=st.session_state.user_id,
                new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
            )

            async for event in events_async:
                if event.content and event.content.parts:
                    for part in event.content.parts:
                        if part.text:
                            full_response += part.text
                            response_placeholder.markdown(full_response + "▌")
                        elif part.function_call:
                            st.info(f"🛠️ **Tool Call:** {part.function_call.name}")
                        elif part.function_response:
                            st.caption("✅ **Data Received from MCP**")
            
            response_placeholder.markdown(full_response)
            st.session_state.messages.append({"role": "assistant", "content": full_response})

    asyncio.run(run_agent_ui())
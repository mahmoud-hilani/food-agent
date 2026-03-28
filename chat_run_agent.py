"""Pure google-genai client without ADK runner setup."""
import os
import sys
import asyncio
from dotenv import load_dotenv

# Optional tools: using `mcp` inside pure loop is often done manually,
# but ADK handles parallel subprocess spawning for you.

load_dotenv()

from google import genai
from google.genai import types

# Setup client from pure GenAI
client = genai.Client()

def get_pure_interaction():
    # Built-in chat loop with direct SDK feature
    print("="*50)
    print("Pure google-genai instance")
    print("="*50)
    
    # You can pass functional tools here
    chat = client.chats.create(
        model="gemini-2.0-flash",
        config=types.GenerateContentConfig(
            # Pass python functions direct here
            tools=[], 
            temperature=0.7,
        )
    )
    return chat

# ADK runners in run_agent.py are built for MCP middleware
# Because they connect standard I/O pipes transparently.
print("[INFO] For MCP tool injection, the Google ADK Framework handles spawned Sub-processes pipes for you automatically.")
print("[INFO] That's why run_agent.py uses the ADK Runner.")

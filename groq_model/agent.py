import os
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.tools import google_search

load_dotenv()

search_agent = Agent(
    name = "search_agent",
    model = "gemini-3.5-flash",
    description="Searches the web and returns the findings.",
    instruction="Use Google Search to answer the query.",
    tools = [google_search]
)

root_agent = Agent(
    name="groq_assistant",
    model=LiteLlm(model="groq/openai/gpt-oss-120b"),
    description="An assistant powered by Groq.",
    instruction="Use search_agent when you need current information.",
    # generate_content_config=types.GenerateContentConfig(
    #     temperature= 1  
    # )
)
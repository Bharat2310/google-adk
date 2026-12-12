from openai.types.webhooks import AgentEnvironmentExpiredWebhookEvent
import os
from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.models.lite_llm import LiteLlm
from google.genai import types
from google.adk.tools import google_search
from google.adk.code_executors import BuiltInCodeExecutor
load_dotenv()

search_agent = Agent(
    name = "search_agent",
    model = "gemini-3.5-flash",
    description="Searches the web and returns the findings.",
    instruction="Use Google Search to answer the query.",
    tools = [google_search]
)

code_executor = Agent(
    name = "code_executor",
    model = "gemini-3.5-flash",
    description="a helpful assistant to run python code",
    instruction= "answer the question correctly. Run and execute python code where ever needed and explain the output of that code   ",
    code_executor= BuiltInCodeExecutor()
)

root_agent = Agent(
    name="groq_assistant",
    model=LiteLlm(model="groq/openai/gpt-oss-120b"),
    description="An assistant powered by Groq.",
    instruction="Use search_agent when you need current information. Use code_executor when you need to execute some code ",
    # generate_content_config=types.GenerateContentConfig(
    #     temperature= 1  
    # )
)
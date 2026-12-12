from google.adk.agents.llm_agent import Agent
from google.adk.models.lite_llm import LiteLlm
from langchain_tavily import TavilySearch
from google.adk.tools.langchain_tool import LangchainTool 

tavily_search = TavilySearch(
    max_results = 5,
    topic = "general"
)

tavily_tool = LangchainTool(tavily_search)

root_agent = Agent(
    model=LiteLlm(model="groq/openai/gpt-oss-120b"),
    name='root_agent',
    description='A helpful assistant that can search the web',
    instruction=('Answer user questions to the best of your knowledge',
    "use the tavily search when you need current information",
    "or need to verify facts"),
    tools= [tavily_tool]
)

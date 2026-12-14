from google.adk.agents.llm_agent import Agent
from google.adk.models import LiteLlm
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from pathlib import Path

folder = Path(__file__).parent.joinpath("files").resolve()
folder.mkdir(exist_ok = True)


root_agent = Agent(
    model=LiteLlm(model = "groq/openai/gpt-oss-120b"),
    name='file_system_agent',
    description='A helpful assistant for user questions.',
    instruction=f"help user manage file in {folder}, use absolute path",
    tools = [
        McpToolset(
            connection_params=StdioConnectionParams(
                server_params= StdioServerParameters(
                    command = "npx",
                    args = ["-y", "@modelcontextprotocol/server-filesystem", str(folder)]
                )
            )
        )
    ]
)

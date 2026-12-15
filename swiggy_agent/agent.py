from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams
 
token = get_swiggy_access_token()  # your OAuth helper
 
swiggy = MCPToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://mcp.swiggy.com/food",
        headers={"Authorization": f"Bearer {token}"},
    ),
)
 
agent = Agent(
    name="food_ordering_agent",
    model="gemini-2.5-pro",
    instruction="Help users order food on Swiggy.",
    tools=[swiggy],
)




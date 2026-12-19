import os
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams

token = os.getenv("SWIGGY_ACCESS_TOKEN")

# Read-only tools only. Cart and order tools are left out on purpose.
swiggy = MCPToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://mcp.swiggy.com/food",
        headers={"Authorization": f"Bearer {token}"},
    ),
    tool_filter=["get_addresses", "search_restaurants",
                 "get_restaurant_menu", "search_menu"],
)
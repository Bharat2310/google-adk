import os
from google.adk.agents import Agent
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StreamableHTTPConnectionParams

token = os.getenv("SWIGGY_ACCESS_TOKEN")

swiggy = MCPToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://mcp.swiggy.com/food",
        headers={"Authorization": f"Bearer {token}"},
    ),
    tool_filter=["get_addresses", "search_restaurants",
                 "get_restaurant_menu", "search_menu"],
)

def check_budget(meal_prices: list[float], budget: float) -> dict:
    """Adds up meal prices and checks them against the budget."""
    total = sum(meal_prices)
    return {"total": total, "budget": budget,
            "within_budget": total <= budget, "remaining": budget - total}

root_agent = Agent(
    name="tiffin_planner",
    model="gemini/gemini-3.1-flash-lite",
    instruction=(
        "You plan tiffin meals for hostel students on Swiggy. "
        "Always call get_addresses first and use the saved address. "
        "Ask for budget, diet and delivery slot if missing. "
        "Use search_menu and get_restaurant_menu to find dishes, "
        "and only recommend restaurants with availabilityStatus OPEN. "
        "Use check_budget for all totals. Never add prices yourself."
    ),
    tools=[swiggy, check_budget],
)



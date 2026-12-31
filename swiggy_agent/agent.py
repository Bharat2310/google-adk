from google.adk.agents import Agent

from .config import MODEL
from .prompts import INSTRUCTION
from .swiggy_mcp import swiggy
from .menu import compact_menu, cached_swiggy
from .pools import join_wing_pool, pool_status, simulate_pool_total, reset_demo_pools
from .planning import (save_preferences, set_groups, auto_plan,
                       set_meal, skip_meal, show_plan, add_students)
from .events import plan_event

root_agent = Agent(
    name="tiffin_planner",
    model=MODEL,
    instruction=INSTRUCTION,
    tools=[swiggy, save_preferences, set_groups,
           join_wing_pool, pool_status, simulate_pool_total, reset_demo_pools,
           auto_plan, set_meal, skip_meal, show_plan,
           plan_event, add_students],
    before_tool_callback=cached_swiggy,
    after_tool_callback=compact_menu,
)
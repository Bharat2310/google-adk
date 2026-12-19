from google.adk.tools import ToolContext
from .config import POOL_TIERS


def discount(count):
    return next((pct for n, pct in POOL_TIERS if count >= n), 0)


def _pool_key(wing, slot):
    return f"{wing.strip().lower()} | {slot.strip().lower().replace(' ', '')}"


def _pool_view(pools, key):
    count = pools.get(key, 0)
    nxt = next(((n, p) for n, p in reversed(POOL_TIERS) if n > count), None)
    return {"pool": key, "students": count, "discount_percent": discount(count),
            "next_tier": (f"{nxt[0] - count} more student(s) unlock {nxt[1]}% off"
                          if nxt else "Top tier reached")}


def join_wing_pool(wing: str, slot: str, students: int,
                   tool_context: ToolContext) -> dict:
    """Adds this many students to the wing's delivery pool for the slot."""
    pools = dict(tool_context.state.get("app:pools", {}))
    key = _pool_key(wing, slot)
    pools[key] = pools.get(key, 0) + students
    tool_context.state["app:pools"] = pools
    tool_context.state["my_pool"] = key
    return _pool_view(pools, key)


def pool_status(wing: str, slot: str, tool_context: ToolContext) -> dict:
    """Shows how many students are in a wing pool and the current discount."""
    return _pool_view(tool_context.state.get("app:pools", {}), _pool_key(wing, slot))


def simulate_pool_total(wing: str, slot: str, total: int,
                        tool_context: ToolContext) -> dict:
    """DEMO ONLY: sets the pool to this total, simulating other students joining."""
    pools = dict(tool_context.state.get("app:pools", {}))
    key = _pool_key(wing, slot)
    pools[key] = total
    tool_context.state["app:pools"] = pools
    tool_context.state["my_pool"] = key
    return _pool_view(pools, key)


def reset_demo_pools(tool_context: ToolContext) -> dict:
    """DEMO ONLY: clears all wing pools so a demo can start fresh."""
    tool_context.state["app:pools"] = {}
    tool_context.state["my_pool"] = ""
    return {"reset": True}
import os
from google.adk.agents import Agent
from google.adk.tools import ToolContext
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


# ---------- menu cleaning ----------

def _walk_items(categories):
    for cat in categories:
        for it in cat.get("items", []):
            yield cat["title"], it
        for sub in cat.get("subcategories", []):
            for it in sub.get("items", []):
                yield f'{cat["title"]} / {sub["title"]}', it


PROTEIN_WORDS = ("paneer", "dal", "chaap", "soya", "rajma", "chole",
                 "egg", "chicken", "raita", "sprout")


def _matches_diet(item, diet):
    diet = (diet or "").lower()
    name = item["name"].lower()
    if diet in ("non-veg", "non veg", "any", ""):
        return True
    if not item.get("isVeg"):
        return False
    if diet == "jain":  # keyword guess, not a real Jain check
        return "no onion no garlic" in name
    if diet == "high-protein":
        return any(w in name for w in PROTEIN_WORDS)
    return True  # plain "veg"


DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]

def _plan_summary(tool_context):
    plan = tool_context.state.get("plan", {})
    per_meal = tool_context.state.get("prefs", {}).get("budget") or 0
    spent = sum(m["price"] for m in plan.values() if not m["skipped"])
    allowance = per_meal * len(plan)
    ordered = {d: plan[d] for d in DAYS if d in plan}
    return {"plan": ordered, "spent": spent, "allowance": allowance,
            "remaining": allowance - spent,
            "skipped_days": [d for d, m in plan.items() if m["skipped"]]}

def set_meal(day: str, dish_name: str, price: float, restaurant: str,
             restaurant_id: str, dish_id: str, tool_context: ToolContext) -> dict:
    """Puts a dish on a day (Mon-Fri) of the weekly plan. Calling it again for the same day swaps the meal."""
    plan = dict(tool_context.state.get("plan", {}))
    plan[day] = {"dish": dish_name, "price": price, "restaurant": restaurant,
                 "restaurant_id": restaurant_id, "dish_id": dish_id, "skipped": False}
    tool_context.state["plan"] = plan
    return _plan_summary(tool_context)

def skip_meal(day: str, tool_context: ToolContext) -> dict:
    """Skips the meal on a day. The money is freed up in the budget."""
    plan = dict(tool_context.state.get("plan", {}))
    if day not in plan:
        return {"error": f"No meal planned for {day}."}
    plan[day] = {**plan[day], "skipped": True}
    tool_context.state["plan"] = plan
    return _plan_summary(tool_context)

def show_plan(tool_context: ToolContext) -> dict:
    """Returns the current weekly plan with spend and remaining budget."""
    return _plan_summary(tool_context)


def compact_menu(tool, args, tool_context, tool_response):
    """Replaces the raw menu with a short, filtered version for the model."""
    if tool.name != "get_restaurant_menu":
        return None
    data = tool_response.get("structuredContent") if isinstance(tool_response, dict) else None
    if not data:
        return None

    prefs = tool_context.state.get("prefs", {})
    budget, diet = prefs.get("budget"), prefs.get("diet", "")
    restaurant = data.get("restaurant", {})
    restaurant_info = {
        "id": restaurant.get("id"),
        "name": restaurant.get("name"),
        "open": restaurant.get("isOpen"),
        "rating": restaurant.get("avgRating"),
        "delivery_minutes": restaurant.get("deliveryTime"),
    }

    seen, matches = set(), []
    for category, it in _walk_items(data.get("categories", [])):
        if it["id"] in seen or not it.get("inStock"):
            continue
        seen.add(it["id"])
        if not _matches_diet(it, diet):
            continue
        matches.append({
            "id": it["id"], "name": it["name"], "price": it["price"],
            "rating": float(it["rating"]) if it.get("rating") else None,
            "has_variants": it.get("hasVariants", False),
            "category": category,
        })

    # Browsing mode: no budget saved, so show the whole menu by category
    if budget is None:
        by_category = {}
        for m in matches:
            by_category.setdefault(m["category"], []).append(
                {"name": m["name"], "price": m["price"], "rating": m["rating"]})
        return {
            "restaurant": restaurant_info,
            "menu_by_category": by_category,
            "page": data.get("page"),
            "has_more_pages": data.get("hasMore"),
            "note": "Show every category and dish listed. "
                    "More pages exist if has_more_pages is true.",
        }

    # Planning mode: budget saved, so filter and rank
    in_budget = [m for m in matches if m["price"] <= budget]
    in_budget.sort(key=lambda m: (-(m["rating"] or 0), m["price"]))
    cheapest = sorted(matches, key=lambda m: m["price"])[:5]
    return {
        "restaurant": restaurant_info,
        "budget": budget,
        "diet": diet,
        "within_budget": in_budget[:8],
        "cheapest_matches_if_none_in_budget": [] if in_budget else cheapest,
        "page": data.get("page"),
        "has_more_pages": data.get("hasMore"),
        "note": "Prices are base prices. Variants and add-ons can change them.",
    }


# ---------- tools ----------

def save_preferences(budget_per_meal: float, diet: str, address_id: str,
                     slot: str, tool_context: ToolContext) -> dict:
    """Saves the student's budget, diet, delivery address and meal slot."""
    tool_context.state["prefs"] = {"budget": budget_per_meal, "diet": diet,
                                   "address_id": address_id, "slot": slot}
    return {"saved": True}


def check_budget(meal_prices: list[float], budget: float) -> dict:
    """Adds up meal prices and checks them against the budget."""
    total = sum(meal_prices)
    return {"total": total, "budget": budget,
            "within_budget": total <= budget, "remaining": budget - total}


# ---------- agent ----------

root_agent = Agent(
    name="tiffin_planner",
    model="gemini-3.1-flash-lite",
    instruction=(
        "You plan tiffin meals for hostel students on Swiggy. "
        "Saved preferences: {prefs?}. "
        "If the user only wants to browse a menu, show it right away and do not "
        "ask for preferences. Ask for budget per meal, diet and delivery slot only "
        "when they want you to plan or pick meals, then call save_preferences once "
        "you have all four. "
        "To find meals, use search_restaurants and search_menu, pick restaurants "
        "that are OPEN, and prefer the highest rated. "
        "After get_restaurant_menu, use only the list it returns. "
        "If within_budget has fewer than 3 dishes and has_more_pages is true, "
        "call get_restaurant_menu again with the next page, at most 3 extra pages. "
        "If nothing fits the budget, say so and show the cheapest matches. "
        "Show dishes with restaurant, price and rating. "
        "Use check_budget for all totals and never add prices yourself. "
        "Never ask the user what to do next when you can search again."
        "Current weekly plan: {plan?}. "
        "When asked to plan a week, find a different dish for each day Mon-Fri from OPEN "
        "restaurants within the saved budget, avoid repeating a dish, and call set_meal "
        "for each day. To skip a meal call skip_meal. To swap a meal, call set_meal again "
        "for that day. After any change, show the plan using only the numbers the tool returned. "
    ),
    tools=[swiggy, check_budget, save_preferences, set_meal, skip_meal, show_plan],
    after_tool_callback=compact_menu,
)
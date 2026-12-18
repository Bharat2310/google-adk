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

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
PROTEIN_WORDS = ("paneer", "dal", "chaap", "soya", "rajma", "chole",
                 "egg", "chicken", "raita", "sprout")
POOL_TIERS = [(10, 15), (5, 10), (3, 5), (1, 0)]  # (min students, % off)


# ---------- helpers ----------

def _discount(count):
    return next((pct for n, pct in POOL_TIERS if count >= n), 0)

def _pool_key(wing, slot):
    return f"{wing.strip().lower()} | {slot.strip().lower().replace(' ', '')}"

def _pool_view(pools, key):
    count = pools.get(key, 0)
    nxt = next(((n, p) for n, p in reversed(POOL_TIERS) if n > count), None)
    return {"pool": key, "students": count, "discount_percent": _discount(count),
            "next_tier": (f"{nxt[0] - count} more student(s) unlock {nxt[1]}% off"
                          if nxt else "Top tier reached")}

def _norm_group(g):
    g = g.strip().lower().replace("_", "-").replace(" ", "-")
    if g in ("nonveg", "non-veg", "non-vegetarian"):
        return "non-veg"
    if g in ("high-protein", "highprotein", "protein"):
        return "high-protein"
    return "veg"

def _norm_day(d):
    return d.strip()[:3].title()

def _walk_items(categories):
    for cat in categories:
        for it in cat.get("items", []):
            yield cat["title"], it
        for sub in cat.get("subcategories", []):
            for it in sub.get("items", []):
                yield f'{cat["title"]} / {sub["title"]}', it

def _matches_diet(d, diet):
    diet = (diet or "").lower()
    name = d["name"].lower()
    if diet in ("non-veg", "non veg", "any", "", "mixed"):
        return True
    if not d["veg"]:
        return False
    if diet == "jain":  # keyword guess, not a real Jain check
        return "no onion no garlic" in name
    if diet == "high-protein":
        return any(w in name for w in PROTEIN_WORDS)
    return True  # plain "veg"

def _pick_dishes(dishes, group, budget):
    pool = [d for d in dishes if d["price"] <= budget]
    if group == "veg":
        pool = [d for d in pool if d["veg"]]
    elif group == "non-veg":
        pool = [d for d in pool if not d["veg"]]
    else:  # high-protein
        pool = [d for d in pool if any(w in d["name"].lower() for w in PROTEIN_WORDS)]
    pool.sort(key=lambda d: (-(d["rating"] or 0), d["price"]))
    seen, out = set(), []
    for d in pool:
        if d["name"] not in seen:
            seen.add(d["name"])
            out.append(d)
    return out

def _plan_summary(tool_context):
    plan = tool_context.state.get("plan", {})
    sizes = tool_context.state.get("group_sizes", {})
    pools = tool_context.state.get("app:pools", {})
    pct = _discount(pools.get(tool_context.state.get("my_pool", ""), 0))
    groups, lines, grand = {}, [], 0
    for group, days in plan.items():
        n = sizes.get(group, 1)
        active = [m for m in days.values() if not m["skipped"]]
        per_student = sum(m["price"] for m in active)
        total = per_student * n
        grand += total
        groups[group] = {"students": n, "per_student": per_student, "group_total": total}
        lines.append(f"**{group.title()}** ({n} student{'s' if n != 1 else ''})")
        for d in DAYS:
            if d in days:
                m = days[d]
                tag = " (skipped)" if m["skipped"] else ""
                lines.append(f"- {d}: {m['dish']} from {m['restaurant']}, ₹{m['price']}{tag}")
        lines.append(f"Per student: ₹{per_student}. Group total: ₹{total}.")
        lines.append("")
    after = round(grand * (1 - pct / 100))
    lines.append(f"**Grand total: ₹{grand}.** Pool discount {pct}%: "
                 f"₹{after} to pay, saving ₹{grand - after}.")
    return {"display": "\n".join(lines), "groups": groups, "grand_total": grand,
            "discount_percent": pct, "total_after_discount": after}


# ---------- menu cleaning ----------

def compact_menu(tool, args, tool_context, tool_response):
    """Saves the restaurant's dishes in state and returns a short view to the model."""
    if tool.name != "get_restaurant_menu":
        return None
    data = tool_response.get("structuredContent") if isinstance(tool_response, dict) else None
    if not data:
        return None

    prefs = tool_context.state.get("prefs", {})
    budget, diet = prefs.get("budget"), prefs.get("diet", "")
    r = data.get("restaurant", {})
    rid = str(r.get("id"))
    info = {"id": rid, "name": r.get("name"), "open": r.get("isOpen"),
            "rating": r.get("avgRating"), "delivery_minutes": r.get("deliveryTime")}

    # save every in-stock dish (merges across pages)
    menus = dict(tool_context.state.get("menus", {}))
    entry = menus.get(rid, {"name": r.get("name"), "dishes": {}})
    dishes = dict(entry["dishes"])
    page_dishes = {}
    for category, it in _walk_items(data.get("categories", [])):
        if not it.get("inStock"):
            continue
        d = {"id": str(it["id"]), "name": it["name"], "price": it["price"],
             "veg": bool(it.get("isVeg")),
             "rating": float(it["rating"]) if it.get("rating") else None,
             "category": category}
        dishes[d["id"]] = d
        page_dishes[d["id"]] = d
    menus[rid] = {"name": r.get("name"), "dishes": dishes}
    tool_context.state["menus"] = menus

    # browsing mode: no budget saved, so show this page of the menu by category
    if budget is None:
        by_category = {}
        for d in page_dishes.values():
            by_category.setdefault(d["category"], []).append(
                {"name": d["name"], "price": d["price"], "rating": d["rating"],
                 "veg": d["veg"]})
        return {"restaurant": info, "menu_by_category": by_category,
                "page": data.get("page"), "has_more_pages": data.get("hasMore"),
                "note": "Show every category and dish listed."}

    # planning mode
    ok = [d for d in dishes.values() if d["price"] <= budget and _matches_diet(d, diet)]
    ok.sort(key=lambda d: (-(d["rating"] or 0), d["price"]))
    cheapest = sorted(dishes.values(), key=lambda d: d["price"])[:3]
    return {"restaurant": info, "budget": budget, "dishes_saved": len(dishes),
            "examples_within_budget": ok[:5],
            "cheapest_if_none": [] if ok else cheapest,
            "page": data.get("page"), "has_more_pages": data.get("hasMore"),
            "note": f"Menu saved. Call auto_plan for each group with restaurant_id {rid}."}


# ---------- preference, group and pool tools ----------

def save_preferences(budget_per_meal: float, diet: str, address_id: str,
                     slot: str, tool_context: ToolContext) -> dict:
    """Saves budget per meal, diet (use 'mixed' for several groups), address id and meal slot."""
    tool_context.state["prefs"] = {"budget": budget_per_meal, "diet": diet,
                                   "address_id": address_id, "slot": slot}
    return {"saved": True}

def set_groups(veg: int, non_veg: int, high_protein: int,
               tool_context: ToolContext) -> dict:
    """Saves how many students eat veg, non-veg and high-protein. Use 0 for none."""
    sizes = {"veg": veg, "non-veg": non_veg, "high-protein": high_protein}
    sizes = {g: n for g, n in sizes.items() if n > 0}
    tool_context.state["group_sizes"] = sizes
    return {"groups": sizes, "total_students": sum(sizes.values())}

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


# ---------- planning tools ----------

def auto_plan(group: str, restaurant_id: str, tool_context: ToolContext) -> dict:
    """Picks 5 different dishes (Mon-Fri) for a diet group from a restaurant's saved menu, within the per-meal budget."""
    group = _norm_group(group)
    budget = tool_context.state.get("prefs", {}).get("budget")
    menu = tool_context.state.get("menus", {}).get(str(restaurant_id))
    if budget is None:
        return {"error": "Budget not saved. Call save_preferences first."}
    if not menu:
        return {"error": f"Menu for {restaurant_id} not loaded. Call get_restaurant_menu for it first."}
    all_dishes = list(menu["dishes"].values())
    picks = _pick_dishes(all_dishes, group, budget)
    if not picks:
        cheapest = sorted(all_dishes, key=lambda d: d["price"])[:3]
        return {"error": f"No {group} dishes within ₹{budget} at {menu['name']}. "
                         "Try another restaurant.",
                "cheapest_overall": [{"name": d["name"], "price": d["price"]} for d in cheapest]}
    chosen = picks[:5]
    repeats = len(chosen) < 5
    while len(chosen) < 5:
        chosen.append(picks[len(chosen) % len(picks)])
    plan = dict(tool_context.state.get("plan", {}))
    plan[group] = {day: {"dish": d["name"], "price": d["price"],
                         "restaurant": menu["name"], "restaurant_id": str(restaurant_id),
                         "dish_id": d["id"], "skipped": False}
                   for day, d in zip(DAYS, chosen)}
    tool_context.state["plan"] = plan
    return {"group": group, "restaurant": menu["name"], "some_dishes_repeat": repeats}

def set_meal(group: str, day: str, dish_name: str, price: float, restaurant: str,
             restaurant_id: str, dish_id: str, tool_context: ToolContext) -> dict:
    """Swaps the meal for a diet group on a day (Mon-Fri). Refuses dishes over budget."""
    budget = tool_context.state.get("prefs", {}).get("budget")
    if budget is not None and price > budget:
        return {"error": f"{dish_name} costs ₹{price}, over the ₹{budget} budget."}
    group, day = _norm_group(group), _norm_day(day)
    plan = dict(tool_context.state.get("plan", {}))
    days = dict(plan.get(group, {}))
    days[day] = {"dish": dish_name, "price": price, "restaurant": restaurant,
                 "restaurant_id": restaurant_id, "dish_id": dish_id, "skipped": False}
    plan[group] = days
    tool_context.state["plan"] = plan
    return _plan_summary(tool_context)

def skip_meal(group: str, day: str, tool_context: ToolContext) -> dict:
    """Skips the meal for a diet group on a day."""
    group, day = _norm_group(group), _norm_day(day)
    plan = dict(tool_context.state.get("plan", {}))
    if day not in plan.get(group, {}):
        return {"error": f"No meal planned for {group} on {day}."}
    days = dict(plan[group])
    days[day] = {**days[day], "skipped": True}
    plan[group] = days
    tool_context.state["plan"] = plan
    return _plan_summary(tool_context)

def show_plan(tool_context: ToolContext) -> dict:
    """Returns every group's weekly plan as ready-to-print text, with totals and pool discount."""
    return _plan_summary(tool_context)


# ---------- agent ----------

root_agent = Agent(
    name="tiffin_planner",
    model="gemini-3.1-flash-lite",
    instruction=(
        "You plan tiffin meals for hostel students on Swiggy. "
        "Saved preferences: {prefs?}. Group sizes: {group_sizes?}. "
        "If the user only wants to browse a menu, show it right away and do not "
        "ask for preferences. "
        "To plan meals you need the delivery address, budget per meal, wing name, "
        "delivery slot, and how many students eat veg, non-veg and high-protein. "
        "Ask only for what is missing and never assume. Call get_addresses to list "
        "addresses and let the user choose. "
        "When you have everything: call save_preferences (diet 'mixed' if there are "
        "several groups), then set_groups, then join_wing_pool with students set to "
        "the total number of students. If the user says other students have joined "
        "the pool, call simulate_pool_total with the new total. "
        "If preferences change, call save_preferences again. "
        "Then call search_restaurants, pick one OPEN restaurant with the highest "
        "rating, and call get_restaurant_menu for it. If dishes_saved is below 15 and "
        "has_more_pages is true, call it again with page=2. "
        "Then call auto_plan once for each group that has students, passing the "
        "restaurant id. If auto_plan returns an error, try another restaurant. "
        "Finally call show_plan and print its display text exactly as given. "
        "To skip a meal use skip_meal. To swap a meal use set_meal. "
        "Never write prices, totals or discounts yourself: copy them from tool results."
    ),
    tools=[swiggy, save_preferences, set_groups, join_wing_pool, pool_status,
           simulate_pool_total, auto_plan, set_meal, skip_meal, show_plan],
    after_tool_callback=compact_menu,
)
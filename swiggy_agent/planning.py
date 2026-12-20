from google.adk.tools import ToolContext
from .config import DAYS
from .menu import pick_dishes
from .pools import discount, _pool_key, _pool_view


def _norm_group(g):
    g = g.strip().lower().replace("_", "-").replace(" ", "-")
    if g in ("nonveg", "non-veg", "non-vegetarian"):
        return "non-veg"
    if g in ("high-protein", "highprotein", "protein"):
        return "high-protein"
    return "veg"


def _norm_day(d):
    return d.strip()[:3].title()


def _plan_summary(tool_context):
    plan = tool_context.state.get("plan", {})
    sizes = tool_context.state.get("group_sizes", {})
    pools = tool_context.state.get("app:pools", {})
    pool_size = pools.get(tool_context.state.get("my_pool", ""), 0)
    pct = discount(pool_size)
    groups, lines, grand = {}, [], 0
    for group, days in plan.items():
        n = sizes.get(group, 1)
        active = [m for m in days.values() if not m["skipped"]]
        per_student = sum(m["price"] for m in active)
        total = per_student * n
        grand += total
        groups[group] = {"students": n, "per_student": per_student, "group_total": total}
        lines.append(f"**{group.title()}** ({n} student{'s' if n != 1 else ''})")
        lines.append("")
        for d in DAYS:
            if d in days:
                m = days[d]
                if m["skipped"]:
                    lines.append(f"- {d}: skipped (not ordered)")
                else:
                    lines.append(f"- {d}: {m['dish']} from {m['restaurant']}, ₹{m['price']}")
        lines.append("")
        lines.append(f"Per student: ₹{per_student}. Group total: ₹{total}.")
        lines.append("")
    total_students = sum(sizes.get(g, 1) for g in plan)
    after = round(grand * (1 - pct / 100))
    lines.append(f"**Students in this order: {total_students}.** "
                 f"Wing pool: {pool_size} students, {pct}% discount.")
    lines.append("")
    lines.append(f"**Grand total: ₹{grand}.** After discount: ₹{after} to pay, "
                 f"saving ₹{grand - after}.")
    return {"display": "\n".join(lines), "groups": groups, "grand_total": grand,
            "students": total_students, "pool_size": pool_size,
            "discount_percent": pct, "total_after_discount": after}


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
    picks = pick_dishes(all_dishes, group, budget)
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
    tool_context.state["last_restaurant_id"] = str(restaurant_id)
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


def add_students(wing: str, slot: str, veg: int, non_veg: int, high_protein: int,
                 tool_context: ToolContext) -> dict:
    """Adds newly joined students to the order and the wing pool, by diet group. Plans meals for any new group and returns the updated plan."""
    added = {"veg": veg, "non-veg": non_veg, "high-protein": high_protein}
    added = {g: n for g, n in added.items() if n > 0}
    if not added:
        return {"error": "Ask the user how many of the new students are veg, non-veg "
                         "and high-protein. Do not guess."}
    sizes = dict(tool_context.state.get("group_sizes", {}))
    for g, n in added.items():
        sizes[g] = sizes.get(g, 0) + n
    tool_context.state["group_sizes"] = sizes

    pools = dict(tool_context.state.get("app:pools", {}))
    key = _pool_key(wing, slot)
    pools[key] = pools.get(key, 0) + sum(added.values())
    tool_context.state["app:pools"] = pools
    tool_context.state["my_pool"] = key

    # a diet group with no plan yet gets one from the same restaurant
    rid = tool_context.state.get("last_restaurant_id")
    for g in added:
        if g not in tool_context.state.get("plan", {}):
            if not rid:
                return {"error": "No restaurant chosen yet. Plan the week first."}
            result = auto_plan(g, rid, tool_context)
            if "error" in result:
                return result
    return _plan_summary(tool_context)


def show_plan(tool_context: ToolContext) -> dict:
    """Returns every group's weekly plan as ready-to-print text, with totals and pool discount."""
    return _plan_summary(tool_context)
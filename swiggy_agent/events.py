from google.adk.tools import ToolContext
from .config import EVENT_TIERS
from .menu import pick_dishes


def _event_discount(n):
    return next((pct for m, pct in EVENT_TIERS if n >= m), 0)


def _split(count, k):
    base, extra = divmod(count, k)
    return [base + (1 if i < extra else 0) for i in range(k)]


def plan_event(event_name: str, headcount: int, veg_count: int, restaurant_id: str,
               per_head_budget: float, tool_context: ToolContext) -> dict:
    """Plans a society event order: splits veg and non-veg attendees across top-rated dishes within the per-head budget, applies the bulk discount, and returns a summary."""
    if not (0 <= veg_count <= headcount):
        return {"error": f"veg_count ({veg_count}) cannot be more than headcount "
                         f"({headcount}). Do NOT guess a corrected number. Ask the user "
                         f"how many of the {headcount} people are vegetarian."}
    if per_head_budget <= 0:
        return {"error": "Budget per head is missing. Ask the user for it. Do not guess."}
    menu = tool_context.state.get("menus", {}).get(str(restaurant_id))
    if not menu:
        return {"error": "Menu not loaded. Call get_restaurant_menu for this restaurant first."}

    non_veg_count = headcount - veg_count
    dishes = list(menu["dishes"].values())
    lines, subtotal = [], 0
    for label, count, group in (("Veg", veg_count, "veg"),
                                ("Non-veg", non_veg_count, "non-veg")):
        if count <= 0:
            continue
        picks = pick_dishes(dishes, group, per_head_budget)[:3]
        if not picks:
            return {"error": f"No {label.lower()} dishes within ₹{per_head_budget} per head at "
                             f"{menu['name']}. Try another restaurant or a higher budget."}
        for d, qty in zip(picks, _split(count, len(picks))):
            if qty == 0:
                continue
            cost = d["price"] * qty
            subtotal += cost
            lines.append(f"- {label}: {qty} x {d['name']} at ₹{d['price']} = ₹{cost}")

    pct = _event_discount(headcount)
    total = round(subtotal * (1 - pct / 100))
    display = [
        f"**{event_name}**: {headcount} people ({veg_count} veg, {non_veg_count} non-veg) "
        f"from {menu['name']}",
        "",
        *lines,
        "",
        f"- **Subtotal:** ₹{subtotal}",
        f"- **Bulk discount ({pct}%):** ₹{total} to pay",
        f"- **Per head:** ₹{round(total / headcount)}",
        "",
        "Assumes one dish portion per person. Delivery fee and taxes not included.",
    ]
    if total > 1000:
        display.append("")
        display.append("Note: Swiggy's MCP caps orders at ₹1,000, so this order can be "
                       "planned here but not placed. A bulk flow would be needed.")
    event = {"name": event_name, "headcount": headcount,
             "restaurant": menu["name"], "total": total}
    tool_context.state["event"] = event
    return {"display": "\n".join(display), **event, "discount_percent": pct}
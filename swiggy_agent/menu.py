from .config import PROTEIN_WORDS, SIDE_WORDS, MIN_MEAL_PRICE


def walk_items(categories):
    """Yields (category name, item) for flat and nested menu categories."""
    for cat in categories:
        for it in cat.get("items", []):
            yield cat["title"], it
        for sub in cat.get("subcategories", []):
            for it in sub.get("items", []):
                yield f'{cat["title"]} / {sub["title"]}', it


def matches_diet(d, diet):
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


def pick_dishes(dishes, group, budget):
    """Main-meal dishes for a diet group within budget, best rated first, no duplicates."""
    pool = [d for d in dishes
            if budget >= d["price"] >= MIN_MEAL_PRICE
            and not any(w in d["name"].lower() for w in SIDE_WORDS)]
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


def compact_menu(tool, args, tool_context, tool_response):
    """after_tool_callback: shrinks Swiggy results and saves menus in state."""
    if tool.name == "search_restaurants":
        sc = tool_response.get("structuredContent") if isinstance(tool_response, dict) else None
        rs = sc.get("restaurants") if isinstance(sc, dict) else None
        if not isinstance(rs, list):
            return None
        keep = ("id", "name", "availabilityStatus", "avgRating", "avgRatingString",
                "deliveryTime", "distance", "slaString", "cuisines")
        return {"restaurants": [{k: r[k] for k in keep if k in r} for r in rs[:8]]}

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
    for category, it in walk_items(data.get("categories", [])):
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
    ok = [d for d in dishes.values() if d["price"] <= budget and matches_diet(d, diet)]
    ok.sort(key=lambda d: (-(d["rating"] or 0), d["price"]))
    cheapest = sorted(dishes.values(), key=lambda d: d["price"])[:3]
    return {"restaurant": info, "budget": budget, "dishes_saved": len(dishes),
            "examples_within_budget": ok[:5],
            "cheapest_if_none": [] if ok else cheapest,
            "page": data.get("page"), "has_more_pages": data.get("hasMore"),
            "note": f"Menu saved. Use restaurant_id {rid} when planning."}
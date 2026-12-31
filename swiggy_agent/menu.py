from . import cache
from .config import PROTEIN_WORDS, SIDE_WORDS, MIN_MEAL_PRICE

CACHEABLE = ("search_restaurants", "get_restaurant_menu")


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


def _trim_restaurants(sc):
    keep = ("id", "name", "availabilityStatus", "avgRating", "avgRatingString",
            "deliveryTime", "distance", "slaString", "cuisines")
    return {"restaurants": [{k: r[k] for k in keep if k in r}
                            for r in sc["restaurants"][:8]]}


def _ingest_menu(data, tool_context):
    """Saves a menu page's dishes in session state and returns the short view for the model."""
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


def cached_swiggy(tool, args, tool_context):
    """before_tool_callback: answers from the cache so the Swiggy call is skipped."""
    if tool.name not in CACHEABLE:
        return None
    data = cache.get(tool.name, args)
    if data is None:
        return None
    if tool.name == "search_restaurants":
        return _trim_restaurants(data)
    return _ingest_menu(data, tool_context)


def compact_menu(tool, args, tool_context, tool_response):
    """after_tool_callback: stores fresh Swiggy results in the cache and shrinks them."""
    if tool.name not in CACHEABLE:
        return None
    sc = tool_response.get("structuredContent") if isinstance(tool_response, dict) else None
    if not isinstance(sc, dict):
        return None  # errors and already-cached answers pass through unchanged

    if tool.name == "search_restaurants":
        if not isinstance(sc.get("restaurants"), list):
            return None
        cache.put(tool.name, args, sc)
        return _trim_restaurants(sc)

    cache.put(tool.name, args, sc)
    return _ingest_menu(sc, tool_context)
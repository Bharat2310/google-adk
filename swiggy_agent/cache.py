import json
import os
import time

from .config import CACHE_FILE, CACHE_MAX_ENTRIES, CACHE_TTL_SECONDS

_store = {}  # key -> {"t": timestamp, "data": ...}


def _key(tool_name, args):
    return tool_name + ":" + json.dumps(args or {}, sort_keys=True, default=str)


def _fresh(entry):
    return entry is not None and time.time() - entry["t"] < CACHE_TTL_SECONDS


def _load():
    if CACHE_FILE and os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, encoding="utf-8") as f:
                _store.update(json.load(f))
        except Exception:
            pass  # a broken cache file is ignored


def _save():
    if CACHE_FILE:
        try:
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(_store, f)
        except Exception:
            pass


def get(tool_name, args):
    entry = _store.get(_key(tool_name, args))
    if _fresh(entry):
        print(f"[cache] HIT  {tool_name}")
        return entry["data"]
    print(f"[cache] MISS {tool_name}")
    return None


def put(tool_name, args, data):
    key = _key(tool_name, args)
    if _fresh(_store.get(key)):
        return  # still fresh: do not extend its life
    if len(_store) >= CACHE_MAX_ENTRIES:
        oldest = min(_store, key=lambda k: _store[k]["t"])
        del _store[oldest]
    _store[key] = {"t": time.time(), "data": data}
    _save()


def clear():
    _store.clear()
    _save()


_load()
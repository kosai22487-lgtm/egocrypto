import time

_cache = {}

def get_cached(key, ttl_seconds, fetch_fn):
    now = time.time()
    item = _cache.get(key)
    if item and (now - item["ts"]) < ttl_seconds:
        return item["data"], True  # Cache HIT
    data = fetch_fn()
    _cache[key] = {"data": data, "ts": now}
    return data, False  # Cache MISS

def clear_cache(key=None):
    if key:
        _cache.pop(key, None)
    else:
        _cache.clear()

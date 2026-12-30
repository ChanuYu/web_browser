CACHE = {}


def get(key):
    return CACHE.get(key)


def put(key, value):
    CACHE[key] = value

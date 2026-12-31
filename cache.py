import time
from dataclasses import dataclass

MAX_CACHE_SIZE = 10000
DEFAULT_EXPR_TIME = 300


@dataclass
class HTTPCacheEntry:
    status_line: tuple[str, str, str]
    headers: dict[str, str]
    content: bytes
    expr: float


class HTTPCache:
    def __init__(self, cache_size=MAX_CACHE_SIZE):
        self.entries: dict[str, HTTPCacheEntry] = {}
        self.max_cache_size = cache_size

    def get(self, key):
        entry = self.entries.get(key)

        if entry is None:
            return None

        if time.time() > entry.expr:
            del self.entries[key]
            return None

        return entry

    def put(self, url, status_line, headers, content, expr=DEFAULT_EXPR_TIME):

        if url not in self.entries and len(self.entries) >= self.max_cache_size:
            oldest_key = next(iter(self.entries))
            del self.entries[oldest_key]

        cache_entry = HTTPCacheEntry(
            status_line=status_line,
            headers=headers.copy(),
            content=content,
            expr=time.time() + expr,
        )
        self.entries[url] = cache_entry

    def clear(self):
        self.entries.clear()

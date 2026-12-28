"""In-process market cache, hourly lookup counter and per-address locks (D4, D6, REQ-2804, REQ-2808).

Process memory only: nothing is written to disk, a database or a log.
"""
import threading
import time
from collections import OrderedDict, deque
from dataclasses import dataclass

TTL_SECONDS = 24 * 3600
MAX_ENTRIES = 50
HOURLY_LIMIT = 20  # D6: a guess, kept in one constant


@dataclass
class CachedSection:
    section: object  # market.Section
    stored_at: float


def normalize(address: str) -> str:
    return " ".join(address.lower().split())


class MarketCache:
    def __init__(self, clock=time.time):
        self.clock = clock
        self._lock = threading.Lock()
        self._entries: OrderedDict[str, dict[str, CachedSection]] = OrderedDict()
        self._uses: deque[float] = deque()
        self._addr_locks: dict[str, threading.Lock] = {}

    def address_lock(self, key: str) -> threading.Lock:
        with self._lock:
            return self._addr_locks.setdefault(key, threading.Lock())

    def get(self, key: str) -> dict:
        """Unexpired sections for the key."""
        with self._lock:
            now = self.clock()
            return {n: c.section for n, c in self._entries.get(key, {}).items() if now - c.stored_at < TTL_SECONDS}

    def put(self, key: str, sections: dict) -> None:
        if not sections:
            return
        with self._lock:
            now = self.clock()
            entry = self._entries.pop(key, {})
            entry.update({n: CachedSection(s, now) for n, s in sections.items()})
            self._entries[key] = entry
            while len(self._entries) > MAX_ENTRIES:
                self._entries.popitem(last=False)

    def take_slot(self) -> bool:
        """Count one provider-stage lookup; False (and no count) when the hourly limit is reached."""
        with self._lock:
            now = self.clock()
            while self._uses and now - self._uses[0] >= 3600:
                self._uses.popleft()
            if len(self._uses) >= HOURLY_LIMIT:
                return False
            self._uses.append(now)
            return True

    def clear(self) -> None:
        with self._lock:
            self._entries.clear()


market_cache = MarketCache()

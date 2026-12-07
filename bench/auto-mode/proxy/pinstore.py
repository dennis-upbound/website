"""An optional pin store that proxy replicas share: one SQLite file (PIN_STORE=<path>) on a common disk.

The decision is reproducible without it. The store
covers what isn't: a fallback on one replica, or a decision model whose answers move with the batch. The
first replica to claim a conversation wins, and the others read its choice. A store error never fails a
request: the replica then decides alone, as it would without a store. SQLite locking needs a local disk or
a volume with working POSIX locks, not NFS.
"""
import json, sqlite3, sys, threading


class PinStore:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, timeout=5, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS pins (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self.lock = threading.Lock()

    def _q(self, sql: str, *args):
        try:
            with self.lock:
                return self.db.execute(sql, args).fetchone()
        except sqlite3.Error as e:
            print(f"pin store: {e}", file=sys.stderr)
            return None

    def get(self, key: str) -> tuple | None:
        row = self._q("SELECT value FROM pins WHERE key = ?", key)
        return tuple(json.loads(row[0])) if row else None

    def claim(self, key: str, value: tuple) -> tuple:
        """Store value unless a pin exists; return the pin that holds (another replica's, if it got there first)."""
        self._q("INSERT OR IGNORE INTO pins VALUES (?, ?)", key, json.dumps(value))
        return self.get(key) or value

    def put(self, key: str, value: tuple):
        self._q("INSERT OR REPLACE INTO pins VALUES (?, ?)", key, json.dumps(value))

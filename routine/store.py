"""Storage. One table of (tab, key, json) rows, on Postgres (Supabase) or, for local trials, SQLite.

Every request runs in one transaction: either all of its changes are saved or none.
Writers take a lock, so two members can never save at the same moment.
"""
import json
import sqlite3
import threading
import time
from contextlib import contextmanager

BIG = ("History", "Ops", "BackupData", "pub:Rows")  # can grow large, so they are never read whole
SCHEMA = "te_routine"     # a private schema: Supabase's public web API does not expose it


class Tx:
    def __init__(self, run, many, table):
        self._run, self._many, self._t, self._cache = run, many, table, None

    def _tabs(self):
        if self._cache is None:
            self._cache = {}
            for tab, key, val in self._run(f"SELECT tab, key, val FROM {self._t} WHERE tab NOT IN (?, ?, ?, ?) ORDER BY seq", BIG):
                self._cache.setdefault(tab, {})[key] = val
        return self._cache

    def all(self, tab):
        """[(key, value)] in the order the rows were first written."""
        assert tab not in BIG
        return [(k, json.loads(v)) for k, v in self._tabs().get(tab, {}).items()]

    def get(self, tab, key, default=None):
        if tab in BIG:
            r = self._run(f"SELECT val FROM {self._t} WHERE tab = ? AND key = ?", (tab, key))
            return json.loads(r[0][0]) if r else default
        v = self._tabs().get(tab, {}).get(key)
        return default if v is None else json.loads(v)

    def peek(self, tab, key, default=None):
        """One value without loading the rest."""
        r = self._run(f"SELECT val FROM {self._t} WHERE tab = ? AND key = ?", (tab, key))
        return json.loads(r[0][0]) if r else default

    def last(self, tab, n):
        r = self._run(f"SELECT key, val FROM {self._t} WHERE tab = ? ORDER BY seq DESC LIMIT {int(n)}", (tab,))
        return [(k, json.loads(v)) for k, v in r]

    def _upsert(self, tab, pairs):
        now = time.time()
        self._many(f"INSERT INTO {self._t} (tab, key, val, ts) VALUES (?, ?, ?, ?) "
                   "ON CONFLICT (tab, key) DO UPDATE SET val = excluded.val, ts = excluded.ts",
                   [(tab, k, v, now) for k, v in pairs])

    def put(self, tab, key, value):
        v = json.dumps(value, ensure_ascii=False)
        self._upsert(tab, [(key, v)])
        if tab not in BIG:
            self._tabs().setdefault(tab, {})[key] = v

    def delete(self, tab, key):
        self._run(f"DELETE FROM {self._t} WHERE tab = ? AND key = ?", (tab, key), False)
        if tab not in BIG:
            self._tabs().get(tab, {}).pop(key, None)

    def fill(self, tab, pairs):
        """Replace a whole tab."""
        self._tabs()
        self._run(f"DELETE FROM {self._t} WHERE tab = ?", (tab,), False)
        new = {k: json.dumps(v, ensure_ascii=False) for k, v in pairs}
        if new:
            self._upsert(tab, list(new.items()))
        self._cache[tab] = new

    def forget_ops(self, days=3):
        self._run(f"DELETE FROM {self._t} WHERE tab = 'Ops' AND ts < ?", (time.time() - days * 86400,), False)


class SqliteStore:
    kind = "sqlite"

    def __init__(self, path):
        self.path, self._lock = str(path), threading.RLock()
        with self._open() as c:
            c.execute("CREATE TABLE IF NOT EXISTS kv (seq INTEGER PRIMARY KEY AUTOINCREMENT, tab TEXT NOT NULL, "
                      "key TEXT NOT NULL, val TEXT NOT NULL, ts REAL NOT NULL, UNIQUE (tab, key))")

    @contextmanager
    def _open(self):
        c = sqlite3.connect(self.path, timeout=20, isolation_level=None)
        try:
            yield c
        finally:
            c.close()

    @contextmanager
    def tx(self, write=False):
        with self._lock, self._open() as c:
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield Tx(lambda q, a=(), rows=True: c.execute(q, a).fetchall(), c.executemany, "kv")
                c.execute("COMMIT")
            except BaseException:
                c.execute("ROLLBACK")
                raise


class PostgresStore:
    kind = "postgres"

    def __init__(self, url):
        from psycopg_pool import ConnectionPool
        # prepare_threshold=None: also works behind Supabase's transaction pooler
        self.pool = ConnectionPool(url, min_size=1, max_size=4, timeout=20, check=ConnectionPool.check_connection,
                                   kwargs={"prepare_threshold": None, "connect_timeout": 10}, open=True)
        t = f"{SCHEMA}.kv"
        with self.pool.connection() as c:
            c.execute("SELECT pg_advisory_xact_lock(7230027)")
            c.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")
            c.execute(f"CREATE TABLE IF NOT EXISTS {t} (seq BIGSERIAL PRIMARY KEY, tab TEXT NOT NULL, key TEXT NOT NULL, "
                      "val TEXT NOT NULL, ts DOUBLE PRECISION NOT NULL, UNIQUE (tab, key))")
            c.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")

    @contextmanager
    def tx(self, write=False):
        with self.pool.connection() as c:  # commits at the end, rolls back on any error
            if write:
                c.execute("SET LOCAL lock_timeout = '20s'")
                c.execute("SELECT pg_advisory_xact_lock(7230027)")

            def run(q, a=(), rows=True):
                cur = c.execute(q.replace("?", "%s"), a)
                return cur.fetchall() if rows else None

            def many(q, seq):
                with c.cursor() as cur:
                    cur.executemany(q.replace("?", "%s"), seq)

            yield Tx(run, many, f"{SCHEMA}.kv")

"""Keep generated browser assets across server restarts."""

from contextlib import closing
from hashlib import sha256
import json
import sqlite3
import time

MAX_ASSET_BYTES = 256 * 1024 * 1024


def asset_namespace(cache_dir, sources):
    """Rotate cached assets when the cache inputs or the exporter change."""
    digest = sha256(str(cache_dir.resolve()).encode())
    for path in sorted(cache_dir.glob("main_file_cache.*")):
        stat = path.stat()
        digest.update(json.dumps((path.name, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)).encode())
    for path in sources:
        digest.update(path.name.encode())
        digest.update(sha256(path.read_bytes()).digest())
    return digest.hexdigest()


class AssetCache:
    def __init__(self, path, namespace, *, budget=MAX_ASSET_BYTES):
        self.path = path
        self.namespace = namespace
        self.budget = budget
        with closing(self.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS assets (
                    namespace TEXT NOT NULL,
                    name TEXT NOT NULL,
                    payload BLOB NOT NULL,
                    used INTEGER NOT NULL,
                    PRIMARY KEY (namespace, name)
                )
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=0.25)

    def get(self, name):
        key = self.namespace, name
        with closing(self.connect()) as db, db:
            row = db.execute("SELECT payload FROM assets WHERE namespace = ? AND name = ?", key).fetchone()
            if row is None:
                return None
            db.execute("UPDATE assets SET used = ? WHERE namespace = ? AND name = ?", (time.time_ns(), *key))
            return row[0]

    def put(self, name, payload):
        if len(payload) > self.budget:
            return
        with closing(self.connect()) as db, db:
            db.execute("""
                INSERT OR REPLACE INTO assets (namespace, name, payload, used)
                VALUES (?, ?, ?, ?)
            """, (self.namespace, name, payload, time.time_ns()))
            db.execute("""
                DELETE FROM assets WHERE (namespace, name) IN (
                    SELECT namespace, name FROM (
                        SELECT namespace, name,
                            SUM(length(payload)) OVER (ORDER BY used DESC, namespace, name) AS bytes
                        FROM assets
                    ) WHERE bytes > ?
                )
            """, (self.budget,))

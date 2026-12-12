"""SQLite storage for resumable Pegasus captures."""

from contextlib import closing, contextmanager
import sqlite3


class CaptureError(RuntimeError):
    pass


@contextmanager
def open_capture(path, *, read_only=False):
    try:
        if read_only:
            connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        else:
            connection = sqlite3.connect(path)
        with closing(connection):
            yield connection
    except sqlite3.Error as error:
        raise CaptureError(f"Capture database {path.name}: {error}") from error


def record_capture(cursor, metadata):
    if cursor.execute("PRAGMA user_version").fetchone()[0] == 0:
        migrate_capture_schema(cursor)
    cursor.execute(
        "INSERT INTO capture (address, size, block_limit, boundary_size) VALUES (?, ?, ?, ?)",
        metadata,
    )
    return cursor.lastrowid


def migrate_capture_schema(cursor):
    has_legacy_capture = cursor.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'capture'"
    ).fetchone()
    if has_legacy_capture:
        cursor.execute("ALTER TABLE capture RENAME TO capture_legacy")
    cursor.execute("""
        CREATE TABLE capture (
            id INTEGER PRIMARY KEY,
            address INTEGER NOT NULL,
            size INTEGER NOT NULL,
            block_limit INTEGER NOT NULL,
            boundary_size INTEGER NOT NULL,
            started_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    if has_legacy_capture:
        cursor.execute("""
            INSERT INTO capture (id, address, size, block_limit, boundary_size, started_at)
            SELECT id, address, size, block_limit, boundary_size, NULL FROM capture_legacy
        """)
        cursor.execute("DROP TABLE capture_legacy")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS blocks (
            address INTEGER NOT NULL,
            size INTEGER NOT NULL CHECK (size > 0),
            data BLOB NOT NULL CHECK (length(data) = size),
            PRIMARY KEY (address, size)
        )
    """)
    cursor.execute("PRAGMA user_version = 1")


def load_capture_metadata(cursor, capture_id=None):
    fields = "SELECT address, size, block_limit, boundary_size FROM capture"
    if capture_id is None:
        metadata = cursor.execute(fields + " ORDER BY id DESC LIMIT 1").fetchone()
    else:
        metadata = cursor.execute(fields + " WHERE id = ?", (capture_id,)).fetchone()
    if metadata is None:
        raise CaptureError("Capture database has no range metadata")
    return metadata


def load_block_ranges(cursor, address, count):
    return cursor.execute(
        "SELECT address, size FROM blocks WHERE address < ? AND address + size > ?",
        (address + count, address),
    ).fetchall()


def store_blocks(cursor, blocks):
    cursor.executemany(
        "INSERT INTO blocks VALUES (?, ?, ?) ON CONFLICT(address, size) DO NOTHING",
        blocks,
    )


def load_blocks(cursor):
    return {
        (address, size): data
        for address, size, data in cursor.execute("SELECT address, size, data FROM blocks")
    }

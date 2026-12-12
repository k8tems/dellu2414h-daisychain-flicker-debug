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


def record_capture(cursor, address, count):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS capture (
            id INTEGER PRIMARY KEY,
            address INTEGER NOT NULL,
            size INTEGER NOT NULL,
            started_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pages (
            address INTEGER PRIMARY KEY,
            data BLOB NOT NULL CHECK (length(data) = 1024)
        )
    """)
    cursor.execute("INSERT INTO capture (address, size) VALUES (?, ?)", (address, count))
    return cursor.lastrowid


def load_capture_metadata(cursor, capture_id=None):
    fields = "SELECT address, size FROM capture"
    if capture_id is None:
        metadata = cursor.execute(fields + " ORDER BY id DESC LIMIT 1").fetchone()
    else:
        metadata = cursor.execute(fields + " WHERE id = ?", (capture_id,)).fetchone()
    if metadata is None:
        raise CaptureError("Capture database has no range metadata")
    return metadata


def store_page(cursor, address, data):
    cursor.execute(
        "INSERT INTO pages (address, data) VALUES (?, ?) ON CONFLICT(address) DO NOTHING",
        (address, data),
    )


def load_pages(cursor, address, count):
    return dict(cursor.execute(
        "SELECT address, data FROM pages WHERE address >= ? AND address < ?",
        (address, address + count),
    ))

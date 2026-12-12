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


def initialize_capture(cursor, metadata):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS capture (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            address INTEGER NOT NULL,
            size INTEGER NOT NULL,
            block_limit INTEGER NOT NULL,
            boundary_size INTEGER NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS blocks (
            address INTEGER NOT NULL,
            size INTEGER NOT NULL CHECK (size > 0),
            data BLOB NOT NULL CHECK (length(data) = size),
            PRIMARY KEY (address, size)
        )
    """)
    cursor.execute(
        "INSERT INTO capture VALUES (1, ?, ?, ?, ?) ON CONFLICT(id) DO NOTHING",
        metadata,
    )


def load_capture_metadata(cursor):
    metadata = cursor.execute(
        "SELECT address, size, block_limit, boundary_size FROM capture WHERE id = 1"
    ).fetchone()
    if metadata is None:
        raise CaptureError("Capture database has no range metadata")
    return metadata


def validate_capture(cursor, metadata):
    if load_capture_metadata(cursor) != metadata:
        raise CaptureError("Capture database does not match the requested range and block plan")


def iter_missing_blocks(cursor, plan):
    saved = set(cursor.execute("SELECT address, size FROM blocks").fetchall())
    return (block for block in plan if block not in saved)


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

import sqlite3
from contextlib import contextmanager
from pathlib import Path


SCHEMA = """
CREATE TABLE IF NOT EXISTS restaurant_tables (
    id INTEGER PRIMARY KEY,
    table_number TEXT NOT NULL UNIQUE,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);
CREATE TABLE IF NOT EXISTS reservations (
    id INTEGER PRIMARY KEY,
    table_id INTEGER NOT NULL REFERENCES restaurant_tables(id),
    customer_name TEXT NOT NULL CHECK (length(trim(customer_name)) > 0),
    reservation_date TEXT NOT NULL,
    start_minute INTEGER NOT NULL CHECK (
        start_minute BETWEEN 660 AND 1260 AND start_minute % 30 = 0
    ),
    end_minute INTEGER NOT NULL CHECK (end_minute = start_minute + 60),
    party_size INTEGER NOT NULL CHECK (party_size BETWEEN 1 AND 6),
    status TEXT NOT NULL CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    booking_source TEXT NOT NULL CHECK (booking_source IN ('ONLINE', 'PHONE')),
    created_at TEXT NOT NULL,
    cancelled_at TEXT
);
CREATE INDEX IF NOT EXISTS reservation_overlap
ON reservations(table_id, reservation_date, status, start_minute, end_minute);
"""


@contextmanager
def connect(path):
    connection = sqlite3.connect(path, timeout=5)
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    tables = [(f"T{number:02}", capacity) for number, capacity in
              enumerate([2] * 4 + [4] * 4 + [6] * 2, start=1)]
    with connect(path) as connection:
        connection.executescript(SCHEMA)
        connection.executemany(
            """INSERT INTO restaurant_tables (table_number, capacity) VALUES (?, ?)
               ON CONFLICT(table_number) DO NOTHING""",
            tables,
        )

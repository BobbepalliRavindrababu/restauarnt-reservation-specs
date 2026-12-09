import re
from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

from database import connect


LOCAL_ZONE = ZoneInfo("Asia/Kolkata")
AVAILABLE_TABLE = """
SELECT t.id, t.table_number
FROM restaurant_tables t
WHERE t.capacity >= :party_size
AND NOT EXISTS (
    SELECT 1 FROM reservations r
    WHERE r.table_id = t.id AND r.reservation_date = :date
      AND r.status = 'CONFIRMED'
      AND r.start_minute < :end AND r.end_minute > :start
)
ORDER BY t.capacity, t.table_number
LIMIT 1
"""


class Unavailable(Exception):
    def __init__(self, day, start, size):
        super().__init__("No suitable table is available at that time.")
        self.day = day
        self.start = start
        self.size = size


def local_now():
    return datetime.now(LOCAL_ZONE)


def parse_date(value):
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise ValueError("Enter a valid date.")


def format_time(minute):
    return f"{minute // 60:02}:{minute % 60:02}"


def utc_stamp():
    return datetime.now(timezone.utc).isoformat()


def parse_party_size(value):
    size = value.strip()
    if not re.fullmatch(r"0*[1-6]", size):
        raise ValueError("Enter a party size from 1 to 6.")
    return int(size.lstrip("0"))


def validate(form, now):
    name = form.get("customer_name", "").strip()
    if not name:
        raise ValueError("Enter a name.")
    day = parse_date(form.get("reservation_date", ""))
    start_time = form.get("start_time", "")
    if not re.fullmatch(r"(?:1[1-9]|2[01]):(?:00|30)", start_time):
        raise ValueError("Choose a half-hour start from 11:00 through 21:00.")
    hour, minute = map(int, start_time.split(":"))
    start = hour * 60 + minute
    if start > 1260:
        raise ValueError("The last start is 21:00.")
    if datetime.combine(day, time(hour, minute), LOCAL_ZONE) < now:
        raise ValueError("Choose a date and time in the future.")
    size = parse_party_size(form.get("party_size", ""))
    return name, day.isoformat(), start, size


def book(path, form, source, clock=local_now):
    name, day, start, size = validate(form, clock())
    with connect(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        table = connection.execute(
            AVAILABLE_TABLE,
            {"date": day, "start": start, "end": start + 60, "party_size": size},
        ).fetchone()
        if table is None:
            raise Unavailable(day, start, size)
        cursor = connection.execute(
            """INSERT INTO reservations
               (table_id, customer_name, reservation_date, start_minute, end_minute,
                party_size, status, booking_source, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 'CONFIRMED', ?, ?)""",
            (table["id"], name, day, start, start + 60, size, source, utc_stamp()),
        )
        return cursor.lastrowid, table["table_number"], day, format_time(start)


def available_starts(path, day, size, now):
    date_string = day.isoformat()
    starts = []
    with connect(path) as connection:
        connection.execute("BEGIN")
        for start in range(660, 1261, 30):
            start_at = datetime.combine(day, time(start // 60, start % 60), LOCAL_ZONE)
            if start_at < now:
                continue
            table = connection.execute(
                AVAILABLE_TABLE,
                {"date": date_string, "start": start, "end": start + 60, "party_size": size},
            ).fetchone()
            if table is not None:
                starts.append(start)
    return starts


def nearest_slot(path, unavailable, now):
    day = date.fromisoformat(unavailable.day)
    starts = available_starts(path, day, unavailable.size, now)
    nearest = min(
        (start for start in starts if start != unavailable.start),
        key=lambda start: (abs(start - unavailable.start), -start),
        default=None,
    )
    return format_time(nearest) if nearest is not None else None


def daily_bookings(path, day):
    with connect(path) as connection:
        return connection.execute(
            """SELECT r.*, t.table_number
               FROM reservations r JOIN restaurant_tables t ON t.id = r.table_id
               WHERE r.reservation_date = ?
               ORDER BY r.start_minute, t.table_number, r.id""",
            (day,),
        ).fetchall()


def cancel(path, reservation_id):
    if not 1 <= reservation_id <= 2**63 - 1:
        return False
    with connect(path) as connection:
        connection.execute(
            """UPDATE reservations SET status = 'CANCELLED', cancelled_at = ?
               WHERE id = ? AND status = 'CONFIRMED'""",
            (utc_stamp(), reservation_id),
        )
        return connection.execute(
            "SELECT 1 FROM reservations WHERE id = ?", (reservation_id,),
        ).fetchone() is not None

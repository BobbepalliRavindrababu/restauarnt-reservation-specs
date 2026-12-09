import re
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from app import create_app
from database import connect
from reservation_service import LOCAL_ZONE


DAY = "2030-06-02"
OTHER_DAY = "2030-06-03"
NOW = datetime(2030, 6, 1, 12, 15, tzinfo=LOCAL_ZONE)


def form(start="12:00", party="6", day=DAY, name="Sample Guest"):
    return dict(customer_name=name, reservation_date=day, start_time=start, party_size=party)


class ReservationsTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.config = dict(DATABASE=self.path, CLOCK=lambda: NOW, TESTING=True)
        self.app = create_app(self.config)
        self.client = self.app.test_client()

    def book(self, **kwargs):
        return self.client.post("/staff/book", data=form(**kwargs))

    def dashboard(self, day=DAY):
        return self.client.get(f"/staff?date={day}").get_data(as_text=True)

    def test_allocation_and_order(self):
        for size, start, name in [("2", "15:00", "Late Guest"), ("3", "12:00", "Early Guest")]:
            self.assertEqual(self.book(party=size, start=start, name=name).status_code, 303)
        page = self.dashboard()
        self.assertLess(page.index("Early Guest"), page.index("Late Guest"))
        self.assertIn("T01", page)
        self.assertIn("T05", page)
        self.assertIn("No bookings", self.dashboard(OTHER_DAY))

    def test_overlaps_and_adjacent_starts(self):
        for _ in range(2):
            self.assertEqual(self.book().status_code, 303)
        for start in ["11:30", "12:00", "12:30"]:
            self.assertEqual(self.book(start=start).status_code, 409)
        self.assertEqual(self.book(start="13:00").status_code, 303)
        self.assertEqual(self.book(start="11:00").status_code, 303)
        self.assertEqual(self.book(day=OTHER_DAY).status_code, 303)

    def test_cancel_history_and_reuse(self):
        for _ in range(2):
            self.assertEqual(self.book().status_code, 303)
        url = "/staff/reservations/1/cancel"
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url, data={"selected_date": DAY}).status_code, 303)
        with connect(self.path) as connection:
            before = connection.execute("SELECT cancelled_at FROM reservations WHERE id = 1").fetchone()[0]
        self.assertIsNotNone(before)
        self.assertEqual(self.client.post(url).status_code, 303)
        self.assertEqual(self.client.post("/staff/reservations/999/cancel").status_code, 404)
        self.assertEqual(self.book().status_code, 303)
        with connect(self.path) as connection:
            rows = connection.execute("SELECT status, cancelled_at, table_id FROM reservations ORDER BY id").fetchall()
        self.assertEqual(rows[0]["status"], "CANCELLED")
        self.assertEqual(rows[0]["cancelled_at"], before)
        self.assertEqual(rows[0]["table_id"], rows[2]["table_id"])
        self.assertIn("CANCELLED", self.dashboard())

    def test_validation(self):
        invalid = [
            {"name": "   "}, {"day": "2030-02-30"}, {"day": "20300602"},
            {"day": "2030-05-31"}, {"day": "2030-06-01", "start": "12:00"},
            {"start": "12:15"}, {"start": "10:30"}, {"start": "21:30"},
            {"start": "22:00"}, {"party": "7"}, {"party": "0"}, {"party": "2.5"},
        ]
        for fields in invalid:
            with self.subTest(fields=fields):
                self.assertEqual(self.book(**fields).status_code, 400)
        self.assertIn("No bookings", self.dashboard())
        self.assertEqual(self.client.get("/staff?date=invalid").status_code, 400)
        self.assertEqual(self.book(start="21:00").status_code, 303)

    def test_concurrent_requests_for_last_table(self):
        self.assertEqual(self.book().status_code, 303)
        barrier = Barrier(2)

        def compete(index):
            with self.app.test_client() as client:
                barrier.wait(timeout=5)
                url = ["/staff/book", "/book"][index]
                return client.post(url, data=form(name=f"Caller {index}")).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(compete, range(2))), [303, 409])
        with connect(self.path) as connection:
            rows = connection.execute("SELECT table_id FROM reservations").fetchall()
        self.assertEqual(len({row["table_id"] for row in rows}), 2)
        self.assertEqual(len(rows), 2)

    def test_customer_confirmation_shared_inventory_and_restart(self):
        self.assertEqual(self.client.get("/").location, "/book")
        response = self.client.post(
            "/book", data=form(name="<Sample>") | {"booking_source": "PHONE"},
            follow_redirects=True,
        )
        self.assertEqual(response.history[0].status_code, 303)
        self.assertIn(b"Booking #1 confirmed", response.data)
        self.assertNotIn(b"Booking #1 confirmed", self.client.get("/book").data)
        self.assertEqual(self.book().status_code, 303)
        self.assertEqual(self.book().status_code, 409)
        restarted = create_app(self.config).test_client()
        page = restarted.get(f"/staff?date={DAY}").data
        for value in [b"&lt;Sample&gt;", b"ONLINE", b"PHONE", b"T09", b"T10"]:
            self.assertIn(value, page)

    def test_nearest_slot_prefers_later_and_does_not_book(self):
        for _ in range(2):
            self.assertEqual(self.book().status_code, 303)
        response = self.client.post("/book", data=form())
        self.assertEqual(response.status_code, 409)
        self.assertIn(b"Try 13:00", response.data)
        with connect(self.path) as connection:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM reservations").fetchone()[0], 2)
        for _ in range(2):
            self.assertEqual(self.book(start="13:00").status_code, 303)
        self.assertIn(b"Try 11:00", self.book().data)

    def test_no_alternative_when_earlier_slot_has_passed(self):
        self.app.config["CLOCK"] = lambda: datetime(2030, 6, 2, 20, 15, tzinfo=LOCAL_ZONE)
        for _ in range(2):
            self.assertEqual(self.book(start="21:00").status_code, 303)
        response = self.book(start="21:00")
        self.assertEqual(response.status_code, 409)
        self.assertIn(b"No other start", response.data)

    def test_customer_slots_filter_by_date_capacity_and_overlap(self):
        for _ in range(2):
            self.assertEqual(self.book().status_code, 303)

        def slots(day, size):
            response = self.client.get(
                "/book", query_string={"reservation_date": day, "party_size": size},
            )
            self.assertEqual(response.status_code, 200)
            return re.findall(rb'<option value="([0-9:]+)"', response.data)

        six = slots(DAY, 6)
        self.assertEqual(six, sorted(six))
        self.assertEqual(six[:2], [b"11:00", b"13:00"])
        self.assertTrue({b"11:30", b"12:00", b"12:30"}.isdisjoint(six))
        self.assertIn(b"12:00", slots(DAY, 2))
        self.assertIn(b"12:00", slots(OTHER_DAY, 6))
        self.assertEqual(slots("2030-06-01", 6)[0], b"12:30")
        self.assertEqual(self.client.post("/staff/reservations/1/cancel").status_code, 303)
        self.assertIn(b"12:00", slots(DAY, 6))

    def test_customer_slots_empty_and_invalid_search(self):
        self.app.config["CLOCK"] = lambda: datetime(2030, 6, 2, 21, 15, tzinfo=LOCAL_ZONE)
        response = self.client.get(f"/book?reservation_date={DAY}&party_size=6")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No available times", response.data)
        self.assertNotIn(b'name="start_time"', response.data)
        response = self.client.get(f"/book?reservation_date={DAY}&party_size=7")
        self.assertEqual(response.status_code, 400)

    def test_staff_available_times_and_daily_bookings(self):
        for _ in range(2):
            self.assertEqual(self.book().status_code, 303)
        page = self.client.get("/staff", query_string={
            "date": DAY, "reservation_date": DAY, "party_size": 6,
        })
        self.assertEqual(page.status_code, 200)
        slots = re.findall(rb'<option value="([0-9:]+)"', page.data)
        self.assertEqual(slots[:2], [b"11:00", b"13:00"])
        self.assertEqual(slots, sorted(slots))
        self.assertNotIn(b"12:00", slots)
        self.assertIn(b"Sample Guest", page.data)
        self.assertLess(page.data.index(b"Available times"), page.data.index(b"Daily bookings"))

        page = self.client.get("/staff", query_string={
            "date": OTHER_DAY, "reservation_date": DAY, "party_size": 6,
        })
        self.assertIn(f"No bookings for {OTHER_DAY}".encode(), page.data)
        self.assertIn(b'<option value="13:00"', page.data)

    def test_foreign_keys_and_status_constraints(self):
        with connect(self.path) as connection:
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        self.assertEqual(self.book().status_code, 303)
        for update in ["table_id = -1", "status = 'UNKNOWN'"]:
            with self.subTest(update=update):
                with self.assertRaises(sqlite3.IntegrityError), connect(self.path) as connection:
                    connection.execute(f"UPDATE reservations SET {update}")

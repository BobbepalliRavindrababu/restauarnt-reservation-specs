# Five-minute demo

Start the app with `& .\.venv\Scripts\python.exe -B app.py`. Use a future date with an empty daily list and synthetic names throughout.

| Time | Action | Expected result |
|---|---|---|
| 0:00 | On `/staff`, choose a future date and party size six, click **Show available times**, then book Sample A at 12:00. | Confirmation assigns T09, and the daily list shows the PHONE booking. |
| 0:45 | On `/book`, choose the date and party size six, click **Show available times**, then book Sample B at 12:00. Refresh the confirmation page. | T10 is assigned. The one-time confirmation disappears on refresh and a single ONLINE booking appears on the staff list. |
| 1:30 | Search again for six seats on both the customer and staff pages. | Both lists skip 12:00 and overlapping starts. The staff daily list remains visible below the picker. |
| 2:15 | Cancel Sample A on the staff dashboard and book Sample C for six at 12:00. | Sample A remains visible as CANCELLED. Sample C gets T09. |
| 3:00 | View another date, then switch back. Restart the server and reopen the original date. | The other date has an empty list. The original date still contains the three records, including the cancellation. |
| 4:00 | Review the allocation query and run the test suite. | Twelve tests pass, including the race for the final six-seat table. |

## Data flow and code review

- [app.py](app.py) parses HTTP form and query parameters, sets PHONE or ONLINE from the endpoint, and calls the service. Invalid booking input returns 400. Unavailable capacity returns 409. Successful POSTs return 303 and a session flash appears on the redirected GET after the database transaction commits.
- [reservation_service.py](reservation_service.py) converts the local date and time into an ISO date and minutes after midnight, validates the fields, and owns the booking transaction. `daily_bookings()` joins reservations to table numbers and sorts by start, table number, and ID. `cancel()` updates only CONFIRMED rows and checks whether the ID exists, preserving the original cancellation timestamp on repeat requests.
- [database.py](database.py) creates the schema and seeds ten tables idempotently. Each operation opens a dedicated connection, enables foreign keys, and waits up to five seconds for SQLite locks. The connection context commits on success, rolls back on exceptions, and closes the connection.
- [templates/dashboard.html](templates/dashboard.html) and [templates/booking.html](templates/booking.html) render the staff and customer flows with shared booking fields and Jinja autoescaping.

## Allocation and concurrency

The availability query filters tables by capacity and uses a correlated `NOT EXISTS` to reject a table when a CONFIRMED row on that date satisfies both overlap predicates:

```sql
r.start_minute < :end AND r.end_minute > :start
```

For a booking from 12:00 to 13:00, a 12:30 candidate overlaps, while a 13:00 start is adjacent because the stored end equals the requested start. The candidate query orders by capacity and table number before applying `LIMIT 1`. The overlap index starts with table ID, date, and status to narrow the lookup.

`BEGIN IMMEDIATE` acquires SQLite's write lock before the service selects a table. The insert and commit happen in that same transaction, so an overlapping request that waits for the lock then sees the saved reservation. The concurrent test starts two requests through different endpoints with one eligible table left and expects one 303, one 409, and exactly two stored reservations including the setup booking.

`nearest_slot()` sorts start times by distance, then by descending time to break ties. It skips the requested and past starts and reuses the allocation query without inserting anything.

## Verification on 9 December 2026

- Python 3.10.6, SQLite 3.37.2, Flask 3.1.3. Flask and timezone data were installed in `.venv`.
- `& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v` passed all seven core tests before the stretch feature and all nine after it.
- A PowerShell here-string piped into `& .\.venv\Scripts\python.exe -B -` ran a temporary Werkzeug development server on loopback with a temporary SQLite file. Python's HTTP client verified 200 for pages and CSS, 400 for missing name, 303 followed by 200 for two successful booking flows and cancellation, and 409 with a suggested slot. It then rebooked the freed table and verified the records after restarting the server on the same database.
- Browser rendering and the JavaScript confirmation dialog still need manual verification. Authentication and CSRF protection are deferred. Keep the prototype on localhost with synthetic data.

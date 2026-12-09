# Restaurant Reservation Manager

Local Flask application for phone and online bookings. Staff can review bookings by date and cancel them. Both booking forms share one SQLite inventory.

## Setup and run

Use Python 3.10 or later with the standard-library SQLite module. From the project directory in PowerShell:

```powershell
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -B app.py
```

Open [the staff dashboard](http://127.0.0.1:5000/staff) or [the customer form](http://127.0.0.1:5000/book). Press Ctrl+C to stop the server. The app creates and seeds `instance/reservations.sqlite3` on first launch and reuses it on restart. The development server binds to `127.0.0.1`. Use synthetic guest names. An optional `FLASK_SECRET_KEY` environment variable keeps session signing stable across restarts. By default the app generates a key each time it starts.

On the customer page or under **Phone booking** in the staff dashboard, choose a date and party size, then select **Show available times**. The menu lists available starts in ascending order. Use the separate **Daily bookings** date filter to review reservations.

## Reservation rules

- T01 through T04 seat two, T05 through T08 seat four, and T09 through T10 seat six. Parties contain one to six guests. The smallest suitable available table wins, with table number breaking ties.
- Starts are every half hour from 11:00 through 21:00 in Asia/Kolkata. Each reservation lasts 60 minutes, service ends at 22:00, and past starts are rejected.
- Confirmed reservations block overlapping intervals. Adjacent reservations can share a table. Cancellation keeps the record, records its cancellation time, and releases the table.
- A full slot may produce a same-day suggestion of the nearest valid start for that party. Equal distances favor the later start. Submitting a suggested time checks availability again.

## Tests

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Tests use temporary SQLite files and a fixed restaurant clock. See [DEMO.md](DEMO.md) for the walkthrough and verification results.

## Limits

This is a localhost prototype. Staff access is unauthenticated and CSRF protection is deferred. Keep the app local. Table inventory and booking duration are fixed. Rescheduling is handled by cancelling and rebooking. All bookings must go through the application service for its overlap guarantee.

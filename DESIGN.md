# Restaurant Reservation Manager — Technical Design

Read REQUIREMENTS.md first. All numerical rules are proposed assumptions, not original customer requirements.

## 1. Architecture and technology
Flask + Python + Jinja2 HTML/CSS + minimal optional JavaScript + standard-library sqlite3. A single server-rendered web application is enough for forms, lists and transaction-based booking logic. SQLite avoids a separate database server; verify Python's sqlite3 module locally. Compared with React/Spring Boot/PostgreSQL, this reduces setup and integration work. Use Flask development server on localhost only.

```mermaid
flowchart TD
 C[Customer booking page] --> F[Flask routes]
 S[Staff booking and daily dashboard] --> F
 F --> V[Server validation and reservation service]
 V --> D[(SQLite database)]
 F --> H[Jinja2 HTML responses]
```

## 2. User workflows
```mermaid
flowchart TD
 A[Staff receives phone call or customer opens booking page] --> B[Enter name, date, time, party size]
 B --> C{Valid input?}
 C -- No --> D[Show validation error]
 C -- Yes --> E[Start write transaction; find suitable free table]
 E --> F{Table found?}
 F -- Yes --> G[Insert confirmed booking and commit]
 G --> H[Show confirmation and table]
 F -- No --> I[Rollback and show unavailable]
 I --> J[Optional nearest slot suggestion]
 J --> B
```
Staff dashboard: choose date (default today), list bookings sorted by start and table; choose Cancel on confirmed booking, confirm action, update status and refresh list. Cancelled rows remain visible and labelled. Customers use only booking form and confirmation; no public daily list. Separation is UX only until authentication is implemented.

## 3. Database design
```mermaid
erDiagram
 RESTAURANT_TABLES ||--o{ RESERVATIONS : assigned_to
 RESTAURANT_TABLES {
  integer id PK
  text table_number UK
  integer capacity
 }
 RESERVATIONS {
  integer id PK
  integer table_id FK
  text customer_name
  text reservation_date
  integer start_minute
  integer end_minute
  integer party_size
  text status
  text booking_source
  text created_at
  text cancelled_at
 }
```
Use ISO YYYY-MM-DD dates and integer minutes since midnight for easy comparisons (12:30 = 750). Use NOT NULL for required columns, positive capacity/party size checks, status CHECK (CONFIRMED/CANCELLED), source CHECK (ONLINE/PHONE), end_minute = start_minute + 60, operating-hour and interval checks. Enable PRAGMA foreign_keys=ON on each connection. Unique table_number; index reservations(table_id,reservation_date,status,start_minute,end_minute). Seed tables idempotently. Store timestamps consistently (UTC ISO strings is fine); compare booking dates/times in Asia/Kolkata. No users table because identity management is out of scope.

## 4. Business logic
### Create reservation
1. Trim name; parse date, start time and integer party size. Validate all rules in REQUIREMENTS.md on the server. Compute end = start + 60.
2. Open a dedicated SQLite connection with busy timeout and execute BEGIN IMMEDIATE before checking availability. This serializes competing writers. Keep transaction short.
3. Select smallest eligible table with no overlapping CONFIRMED reservation on that date. Use parameterized SQL:
```sql
SELECT t.id, t.table_number, t.capacity
FROM restaurant_tables t
WHERE t.capacity >= :party_size
AND NOT EXISTS (
  SELECT 1 FROM reservations r
  WHERE r.table_id = t.id
    AND r.reservation_date = :date
    AND r.status = 'CONFIRMED'
    AND r.start_minute < :requested_end
    AND r.end_minute > :requested_start
)
ORDER BY t.capacity, t.table_number
LIMIT 1;
```
4. If available, insert reservation and commit; otherwise rollback and show unavailable. Handle lock/database errors gracefully; never report success before commit. All booking entry points must use this same service. A transaction without an appropriate lock or a unique start-time constraint alone would not prevent overlapping durations.

### Overlap examples
Existing 12:00–13:00: 12:30–13:30 conflicts; 11:30–12:30 conflicts; 13:00–14:00 does not. Different tables, dates and cancelled bookings do not conflict. Intervals are half-open [start,end).

### Cancel
Update status to CANCELLED and cancelled_at in a transaction only when currently CONFIRMED. Return success if already cancelled; 404 if unknown. Use POST, not GET, for changes.

### Nearest free slot (stretch)
Enumerate valid 30-minute starts from 11:00 through 21:00 on requested date; exclude past starts and requested full slot. Sort by absolute difference from requested start, later first on ties. Check capacity and overlap using the same availability query; return first free start, otherwise none. Read-only suggestion; recheck on booking because availability can change.

## 5. HTTP/API design
Server-rendered application: HTTP form endpoints are sufficient; no separate JSON REST API required. Form payloads use customer_name, reservation_date, start_time (HH:MM), party_size. Booking source is set by route, not trusted form input.

| Method / route | Input | Result |
|---|---|---|
| GET / | — | Redirect to /book |
| GET /book | — | Customer form |
| POST /book | Booking form | 200 confirmation after POST/redirect/GET using a private session flash; 400 invalid; 409 unavailable with optional suggestion |
| GET /staff | date (optional) | Daily bookings and phone booking form |
| POST /staff/book | Booking form | Redirect to dashboard on success; 400 invalid; 409 unavailable |
| POST /staff/reservations/<id>/cancel | Reservation ID; selected date for redirect | 303 redirect on success; 404 unknown |

Successful customer POST returns 303 to /book with one-time confirmation flash; refreshing does not duplicate the POST. Set Flask secret via environment or a local generated development secret; no sensitive data in logs. Staff routes are intentionally unauthenticated for local demo; production access controls are deferred. Use parameterized SQL and Jinja autoescaping. Optional JSON endpoints only if required later.

## 6. UI
Customer: name/date/time/party-size form, submit button, confirmation (booking ID/table/time), validation or unavailable feedback, optional suggested slot. Staff: date selector, phone booking form, daily table (time, name, table, party size, source, status, cancel action). Basic responsive CSS, no frontend build process.

## 7. Project structure
```
app.py                 # Flask routes and form handling
 database.py            # schema, connections, seed
 reservation_service.py # validation, allocation, booking, cancellation, suggestions
 templates/             # base, booking, dashboard
 static/style.css
 tests/test_reservations.py
 requirements.txt
 README.md
 DEMO.md
```
Use temporary isolated databases for tests. Default local DB file is ignored by Git. Prefer Python unittest (no extra dependency).

## 8. Verification and demo
- Valid 2-person booking chooses T01; 3-person booking chooses a 4-seater; 7-person rejected.
- Fill all eligible tables for a given slot; next request rejected; different tables can share a time.
- Test partial overlaps in both directions, exact overlap, adjacent slots and different dates.
- Cancel an existing booking; repeat booking succeeds; cancellation history remains.
- Test invalid name, date, past time, interval, closing time, party size; unknown cancellation.
- Concurrent requests for the only suitable remaining table: at most one conflicting booking succeeds.
- Verify day filter, persistence after restart, customer/staff shared inventory, nearest slot and no-slot outcome.
- Use future dates in automated tests; use a fixed injected clock where useful. Record actual test results rather than claiming unrun tests passed.

## 9. Trade-offs and limitations
Fixed durations and static table inventory simplify the prototype. SQLite serializes writes, appropriate for a small local demo; a larger multi-site system could use PostgreSQL. No authentication, CSRF protection, customer self-cancellation or table combinations in baseline. Do not deploy publicly. No actual customer data. The system prevents overlap through its application transaction; external direct database writes are outside its guarantee. Stretch is optional and must not compromise core functionality.

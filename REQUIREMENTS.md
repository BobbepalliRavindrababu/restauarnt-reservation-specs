# Restaurant Reservation Manager — Requirements

## 1. Customer problem
A neighborhood restaurant takes bookings by phone and loses track of them. It needs a simple way to manage reservations.

## 2. Confirmed scope (from the supplied assessment)
| ID | Requirement | Acceptance criterion |
|---|---|---|
| FR1 | Book a table by name, date, time and party size | Valid input creates a persistent booking with an assigned table and confirmation |
| FR2 | View the day's bookings | Staff can select a date and see bookings ordered by time, including status |
| FR3 | Prevent double-booking of the same table and time | Conflicting active bookings cannot be saved, including simultaneous requests |
| FR4 | Cancel a booking | Cancellation persists and immediately releases the table |
| FR5 | Stretch: suggest nearest free slot when requested time is full | Return a valid alternative for the same party size on the requested date, or explain none exists |

## 3. Proposed scope and assumptions (not customer-confirmed)
The panel has delegated unspecified decisions to the candidate. The following are proposed defaults, based on our discussion:
- Users: restaurant staff (phone bookings, daily list, cancellation) and customers (direct online booking as an enhancement). Both use the same booking logic. Customer accounts and self-cancellation are not required for this prototype.
- Inventory: 10 seeded tables: T01–T04 seat 2; T05–T08 seat 4; T09–T10 seat 6. No combined tables.
- Hours: 11:00–22:00 daily, local restaurant time (Asia/Kolkata); fixed 60-minute reservations, starting every 30 minutes; last start 21:00. No overnight bookings.
- Automatic assignment: smallest available table that accommodates the party, then table number as tie-breaker.
- Accept party sizes 1–6 only; reject past dates/times, empty names and invalid date/time or interval. No invented maximum booking horizon.
- Cancellation changes status to CANCELLED; retain record; repeated cancellation is harmless. Confirmed reservations alone occupy tables.
- Stretch: nearest valid start on the same date, earlier or later, excluding past times; prefer later when equally close. Suggestion is not a reservation.
- Local demonstration only, sample data only. Staff authentication and customer identity verification deferred; staff routes are not secure merely because they are separate. Do not expose the prototype publicly. Production would require staff authentication/authorization and CSRF protection.

## 4. Non-functional requirements
- Correctness: validate on server; atomic availability check and insertion; parameterized SQL; database foreign keys and constraints.
- Usability: clear forms, simple daily list, readable validation errors, confirmation, cancellation feedback and empty states.
- Persistence: SQLite file survives restart. No external service required at runtime.
- Maintainability: simple functions, separate routes/business logic/data access, understandable code and documented setup.
- Testing: demonstrate core requirements with synthetic data; include automated tests for overlap, allocation, cancellation, validation and concurrency.

## 5. Out of scope
Payments, SMS/email, customer login, table combinations, editing/rescheduling (cancel and rebook), analytics, cloud deployment, production authentication and advanced styling. Direct online booking is an enhancement, not a confirmed requirement; keep the staff workflow working first.

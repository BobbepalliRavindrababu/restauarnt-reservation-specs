import os
import secrets
import sqlite3
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, url_for

import reservation_service as service
from database import initialize


def create_app(config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE=Path(app.instance_path) / "reservations.sqlite3",
        SECRET_KEY=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32),
        CLOCK=service.local_now,
    )
    app.config.update(config or {})
    initialize(app.config["DATABASE"])
    app.add_template_filter(service.format_time, "slot_time")

    def today():
        return app.config["CLOCK"]().date().isoformat()

    def dashboard(day, form=None, error=None, alternative=None):
        return render_template(
            "dashboard.html", day=day, today=today(), form=form or {},
            error=error, alternative=alternative,
            bookings=service.daily_bookings(app.config["DATABASE"], day),
        )

    def submit(source):
        form = request.form
        selected_date = today()
        if source == "PHONE":
            try:
                selected_date = service.parse_date(form.get("selected_date", today())).isoformat()
            except ValueError:
                pass
        try:
            booking_id, table, day, start = service.book(
                app.config["DATABASE"], form, source, app.config["CLOCK"],
            )
        except (ValueError, service.Unavailable) as error:
            status = 409 if isinstance(error, service.Unavailable) else 400
            alternative = None
            if status == 409:
                slot = service.nearest_slot(app.config["DATABASE"], error, app.config["CLOCK"]())
                alternative = (
                    f"Try {slot} on {error.day}. Availability may change."
                    if slot else "No other start is available for this party on that date."
                )
            if source == "PHONE":
                return dashboard(selected_date, form, str(error), alternative), status
            return render_template(
                "booking.html", today=today(), form=form, error=str(error),
                alternative=alternative,
            ), status
        flash(f"Booking #{booking_id} confirmed for {day} at {start}. Table {table}.")
        if source == "PHONE":
            return redirect(url_for("staff", date=day), code=303)
        return redirect(url_for("customer_booking"), code=303)

    @app.errorhandler(sqlite3.DatabaseError)
    def database_error(error):
        app.logger.error("Database operation failed (%s)", type(error).__name__)
        return render_template("error.html"), 503

    @app.get("/")
    def home():
        return redirect(url_for("customer_booking"))

    @app.route("/book", methods=["GET", "POST"])
    def customer_booking():
        if request.method == "POST":
            return submit("ONLINE")
        return render_template("booking.html", today=today(), form={})

    @app.get("/staff")
    def staff():
        try:
            day = service.parse_date(request.args.get("date", today())).isoformat()
        except ValueError as error:
            return dashboard(today(), error=str(error)), 400
        return dashboard(day)

    @app.post("/staff/book")
    def staff_booking():
        return submit("PHONE")

    @app.post("/staff/reservations/<int:reservation_id>/cancel")
    def staff_cancel(reservation_id):
        if not service.cancel(app.config["DATABASE"], reservation_id):
            abort(404)
        try:
            day = service.parse_date(request.form.get("selected_date", today())).isoformat()
        except ValueError:
            day = today()
        flash(f"Booking #{reservation_id} cancelled.")
        return redirect(url_for("staff", date=day), code=303)

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1")

"""
Delivery person management and shipment tracking routes.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from auth import login_required, role_required, log_action, get_current_user
from database import get_db, close_db
from logging_config import get_logger
import sqlite3
from datetime import datetime, timedelta
import secrets

logger = get_logger(__name__)
delivery_bp = Blueprint("delivery", __name__, url_prefix="/delivery")


def gen_tracking(n=12):
    return "TRK" + secrets.token_hex(n // 2).upper()[:n]


# ─── Delivery Persons ───────────────────────────────────────────

@delivery_bp.route("/persons")
@login_required
@role_required("Admin", "Employee")
def list_delivery_persons():
    user = get_current_user()
    conn = get_db()
    try:
        persons = conn.execute(
            "SELECT * FROM delivery_persons WHERE is_active=1 ORDER BY full_name"
        ).fetchall()
        stats = conn.execute(
            """SELECT dp.id, COUNT(s.id) as active_shipments
               FROM delivery_persons dp
               LEFT JOIN shipments s ON dp.id=s.delivery_person_id AND s.status NOT IN ('Delivered','Cancelled')
               GROUP BY dp.id"""
        ).fetchall()
        active_map = {r["id"]: r["active_shipments"] for r in stats}
        return render_template("delivery/persons.html", persons=persons, active_map=active_map, user=user)
    finally:
        close_db(conn)


@delivery_bp.route("/persons/add", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def add_delivery_person():
    user = get_current_user()
    if request.method == "POST":
        data = {
            "full_name": request.form.get("full_name", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "email": request.form.get("email", "").strip() or None,
            "vehicle_type": request.form.get("vehicle_type", "Bike"),
            "vehicle_number": request.form.get("vehicle_number", "").strip() or None,
            "license_number": request.form.get("license_number", "").strip() or None,
            "zone": request.form.get("zone", "").strip() or None,
            "joined_date": request.form.get("joined_date") or None,
        }
        if not data["full_name"] or not data["phone"]:
            flash("Name and phone are required.", "danger")
            return render_template("delivery/add_person.html", user=user)
        conn = get_db()
        try:
            conn.execute(
                """INSERT INTO delivery_persons (full_name,phone,email,vehicle_type,vehicle_number,
                   license_number,zone,joined_date) VALUES (?,?,?,?,?,?,?,?)""",
                tuple(data.values())
            )
            conn.commit()
            flash("Delivery person added!", "success")
            return redirect(url_for("delivery.list_delivery_persons"))
        except sqlite3.IntegrityError:
            flash("Phone or email already registered.", "danger")
        finally:
            close_db(conn)
    return render_template("delivery/add_person.html", user=user)


@delivery_bp.route("/persons/<int:id>/edit", methods=["GET", "POST"])
@login_required
@role_required("Admin")
def edit_delivery_person(id):
    user = get_current_user()
    conn = get_db()
    try:
        person = conn.execute("SELECT * FROM delivery_persons WHERE id=?", (id,)).fetchone()
        if not person:
            flash("Not found.", "danger")
            return redirect(url_for("delivery.list_delivery_persons"))
        if request.method == "POST":
            conn.execute(
                """UPDATE delivery_persons SET full_name=?,phone=?,email=?,vehicle_type=?,
                   vehicle_number=?,license_number=?,zone=?,is_available=?,updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (
                    request.form.get("full_name"),
                    request.form.get("phone"),
                    request.form.get("email") or None,
                    request.form.get("vehicle_type"),
                    request.form.get("vehicle_number") or None,
                    request.form.get("license_number") or None,
                    request.form.get("zone") or None,
                    1 if request.form.get("is_available") else 0,
                    id,
                )
            )
            conn.commit()
            flash("Updated successfully!", "success")
            return redirect(url_for("delivery.list_delivery_persons"))
        return render_template("delivery/edit_person.html", person=person, user=user)
    finally:
        close_db(conn)


@delivery_bp.route("/persons/<int:id>/toggle", methods=["POST"])
@login_required
@role_required("Admin")
def toggle_delivery_person(id):
    conn = get_db()
    try:
        conn.execute(
            "UPDATE delivery_persons SET is_active=CASE WHEN is_active=1 THEN 0 ELSE 1 END WHERE id=?", (id,)
        )
        conn.commit()
        flash("Status updated.", "success")
    finally:
        close_db(conn)
    return redirect(url_for("delivery.list_delivery_persons"))


# ─── Shipments ──────────────────────────────────────────────────

@delivery_bp.route("/shipments")
@login_required
@role_required("Admin", "Employee")
def list_shipments():
    user = get_current_user()
    conn = get_db()
    try:
        shipments = conn.execute(
            """SELECT s.*, o.total_amount, o.quantity, o.status as order_status,
                      i.product_name, u.full_name as customer_name,
                      dp.full_name as courier_name, dp.phone as courier_phone,
                      dp.vehicle_type
               FROM shipments s
               JOIN orders o ON s.order_id=o.id
               JOIN inventory i ON o.product_id=i.id
               JOIN users u ON o.user_id=u.id
               LEFT JOIN delivery_persons dp ON s.delivery_person_id=dp.id
               ORDER BY s.created_at DESC"""
        ).fetchall()
        return render_template("delivery/shipments.html", shipments=shipments, user=user)
    finally:
        close_db(conn)


@delivery_bp.route("/shipments/create/<int:order_id>", methods=["GET", "POST"])
@login_required
@role_required("Admin", "Employee")
def create_shipment(order_id):
    user = get_current_user()
    conn = get_db()
    try:
        order = conn.execute(
            """SELECT o.*, i.product_name, u.full_name as customer_name
               FROM orders o JOIN inventory i ON o.product_id=i.id
               JOIN users u ON o.user_id=u.id WHERE o.id=?""", (order_id,)
        ).fetchone()
        if not order:
            flash("Order not found.", "danger")
            return redirect(url_for("orders.list_orders"))

        existing = conn.execute("SELECT id FROM shipments WHERE order_id=?", (order_id,)).fetchone()
        if existing:
            flash("Shipment already created for this order.", "warning")
            return redirect(url_for("delivery.view_shipment", id=existing["id"]))

        persons = conn.execute(
            "SELECT * FROM delivery_persons WHERE is_active=1 AND is_available=1 ORDER BY full_name"
        ).fetchall()

        if request.method == "POST":
            dp_id = request.form.get("delivery_person_id") or None
            carrier = request.form.get("carrier", "Internal")
            est_delivery = request.form.get("estimated_delivery") or None
            shipping_cost = float(request.form.get("shipping_cost", 0))
            delivery_address = request.form.get("delivery_address", "").strip()
            notes = request.form.get("notes", "").strip()
            tracking = gen_tracking()

            conn.execute(
                """INSERT INTO shipments (order_id,delivery_person_id,tracking_number,carrier,
                   status,estimated_delivery,shipping_cost,delivery_address,notes)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (order_id, dp_id, tracking, carrier, "Preparing", est_delivery, shipping_cost, delivery_address, notes)
            )
            sid = conn.execute("SELECT last_insert_rowid() as id").fetchone()["id"]

            # First tracking event
            conn.execute(
                "INSERT INTO shipment_events (shipment_id,status,location,description) VALUES (?,?,?,?)",
                (sid, "Preparing", "Warehouse", "Order received and being prepared for dispatch")
            )

            # Update order status
            conn.execute("UPDATE orders SET status='Processing' WHERE id=?", (order_id,))

            # Mark delivery person as busy
            if dp_id:
                conn.execute("UPDATE delivery_persons SET is_available=0 WHERE id=?", (dp_id,))

            conn.commit()
            log_action(user["id"], "CREATE_SHIPMENT", "shipments", sid)
            flash(f"Shipment created! Tracking: {tracking}", "success")
            return redirect(url_for("delivery.view_shipment", id=sid))

        return render_template("delivery/create_shipment.html", order=order, persons=persons, user=user)
    finally:
        close_db(conn)


@delivery_bp.route("/shipments/<int:id>")
@login_required
def view_shipment(id):
    user = get_current_user()
    conn = get_db()
    try:
        shipment = conn.execute(
            """SELECT s.*, o.total_amount, o.quantity, o.status as order_status,
                      i.product_name, i.image_url, u.full_name as customer_name, u.email as customer_email,
                      dp.full_name as courier_name, dp.phone as courier_phone, dp.vehicle_type,
                      dp.vehicle_number, dp.rating as courier_rating
               FROM shipments s
               JOIN orders o ON s.order_id=o.id
               JOIN inventory i ON o.product_id=i.id
               JOIN users u ON o.user_id=u.id
               LEFT JOIN delivery_persons dp ON s.delivery_person_id=dp.id
               WHERE s.id=?""", (id,)
        ).fetchone()
        if not shipment:
            flash("Shipment not found.", "danger")
            return redirect(url_for("delivery.list_shipments"))

        events = conn.execute(
            "SELECT * FROM shipment_events WHERE shipment_id=? ORDER BY created_at ASC", (id,)
        ).fetchall()

        if user["role"] in ("Admin", "Employee"):
            persons = conn.execute(
                "SELECT * FROM delivery_persons WHERE is_active=1 ORDER BY full_name"
            ).fetchall()
        else:
            persons = []

        return render_template("delivery/view_shipment.html",
                               shipment=shipment, events=events, persons=persons, user=user)
    finally:
        close_db(conn)


@delivery_bp.route("/shipments/<int:id>/update", methods=["POST"])
@login_required
@role_required("Admin", "Employee")
def update_shipment(id):
    user = get_current_user()
    conn = get_db()
    try:
        status = request.form.get("status")
        location = request.form.get("location", "")
        description = request.form.get("description", "")
        dp_id = request.form.get("delivery_person_id") or None

        valid_statuses = ["Preparing", "Dispatched", "In Transit", "Out for Delivery", "Delivered", "Failed", "Returned"]
        if status not in valid_statuses:
            flash("Invalid status.", "danger")
            return redirect(url_for("delivery.view_shipment", id=id))

        shipment = conn.execute("SELECT * FROM shipments WHERE id=?", (id,)).fetchone()

        conn.execute(
            """UPDATE shipments SET status=?,delivery_person_id=?,updated_at=CURRENT_TIMESTAMP
               WHERE id=?""",
            (status, dp_id or shipment["delivery_person_id"], id)
        )

        if status == "Delivered":
            conn.execute(
                "UPDATE shipments SET actual_delivery=CURRENT_TIMESTAMP WHERE id=?", (id,)
            )
            conn.execute("UPDATE orders SET status='Completed' WHERE id=?", (shipment["order_id"],))
            if shipment["delivery_person_id"]:
                conn.execute(
                    """UPDATE delivery_persons SET is_available=1,
                       total_deliveries=total_deliveries+1 WHERE id=?""",
                    (shipment["delivery_person_id"],)
                )

        conn.execute(
            "INSERT INTO shipment_events (shipment_id,status,location,description) VALUES (?,?,?,?)",
            (id, status, location, description)
        )

        if dp_id and dp_id != str(shipment["delivery_person_id"]):
            if shipment["delivery_person_id"]:
                conn.execute("UPDATE delivery_persons SET is_available=1 WHERE id=?", (shipment["delivery_person_id"],))
            conn.execute("UPDATE delivery_persons SET is_available=0 WHERE id=?", (dp_id,))

        conn.commit()
        log_action(user["id"], "UPDATE_SHIPMENT", "shipments", id)
        flash(f"Shipment updated to '{status}'.", "success")
    except Exception as e:
        logger.error(f"Error updating shipment: {e}")
        flash("Error updating shipment.", "danger")
    finally:
        close_db(conn)
    return redirect(url_for("delivery.view_shipment", id=id))


@delivery_bp.route("/track/<tracking_number>")
def track_order(tracking_number):
    conn = get_db()
    try:
        shipment = conn.execute(
            """SELECT s.*, i.product_name, dp.full_name as courier_name, dp.phone as courier_phone
               FROM shipments s
               JOIN orders o ON s.order_id=o.id
               JOIN inventory i ON o.product_id=i.id
               LEFT JOIN delivery_persons dp ON s.delivery_person_id=dp.id
               WHERE s.tracking_number=?""", (tracking_number,)
        ).fetchone()
        events = []
        if shipment:
            events = conn.execute(
                "SELECT * FROM shipment_events WHERE shipment_id=? ORDER BY created_at ASC",
                (shipment["id"],)
            ).fetchall()
        return render_template("delivery/track.html", shipment=shipment, events=events, tracking_number=tracking_number)
    finally:
        close_db(conn)


@delivery_bp.route("/my-orders")
@login_required
def my_shipments():
    """User's own order tracking page."""
    user = get_current_user()
    conn = get_db()
    try:
        shipments = conn.execute(
            """SELECT s.*, o.total_amount, o.quantity as order_qty, o.order_date,
                      o.id as order_id, i.product_name, i.image_url,
                      dp.full_name as courier_name, dp.phone as courier_phone
               FROM shipments s
               JOIN orders o ON s.order_id=o.id
               JOIN inventory i ON o.product_id=i.id
               LEFT JOIN delivery_persons dp ON s.delivery_person_id=dp.id
               WHERE o.user_id=?
               ORDER BY s.created_at DESC""",
            (user["id"],)
        ).fetchall()
        return render_template("delivery/my_shipments.html", shipments=shipments, user=user)
    except Exception as e:
        logger.error(f"My shipments error: {e}")
        flash("Failed to load shipments.", "danger")
        return redirect(url_for("orders.list_orders"))
    finally:
        close_db(conn)

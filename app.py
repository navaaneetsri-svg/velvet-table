
import os
import sqlite3

from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask import (
    Flask, render_template, request, jsonify,
    redirect, url_for, session, flash
)

from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "script-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'"
    )
    return response

limiter = Limiter(
    key_func=get_remote_address,
    app=app,
    storage_uri="memory://"
)

app.secret_key = os.environ.get("SECRET_KEY")

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FLASK_ENV") == "production"
)

if not app.secret_key:
    raise RuntimeError("SECRET_KEY environment variable is not set")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME")
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH")


DATABASE = "restaurant.db"

# Prices are verified on the server, not trusted from the browser.
MENU = {
    "Signature Indian Thali": 699,
    "Classic Italian Pasta": 349,
    "Woodfired Pizza": 449,
    "Chef's Special Platter": 549
}


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection



def init_db():
    connection = get_db()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL,
            address TEXT NOT NULL,
            payment TEXT NOT NULL,
            total INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add status to existing databases if it is missing.
    columns = connection.execute(
        "PRAGMA table_info(orders)"
    ).fetchall()

    if not any(column["name"] == "status" for column in columns):
        connection.execute("""
            ALTER TABLE orders
            ADD COLUMN status TEXT NOT NULL DEFAULT 'Pending'
        """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            price INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id)
        )
    """)

    connection.commit()
    connection.close()



@app.route("/")
def home():
    return render_template("index.html")


@app.route("/checkout")
def checkout_page():
    return render_template("checkout.html")


@app.route("/track-order", methods=["GET", "POST"])
def track_order():
    order = None
    error = None

    if request.method == "POST":
        order_id = request.form.get("order_id", "").strip()
        phone = request.form.get("phone", "").strip()

        if not order_id.isdigit() or not phone:
            error = "Please enter a valid Order ID and phone number."
        else:
            connection = get_db()

            order = connection.execute("""
                SELECT id, total, status
                FROM orders
                WHERE id = ? AND phone = ?
            """, (int(order_id), phone)).fetchone()

            connection.close()

            if order is None:
                error = "Order not found. Please check your details."

    return render_template(
        "track_order.html",
        order=order,
        error=error
    )


@app.route("/place-order", methods=["POST"])
def place_order():
    data = request.get_json(silent=True)

    if not data:
        return jsonify({"error": "Invalid order data"}), 400

    name = str(data.get("name", "")).strip()
    phone = str(data.get("phone", "")).strip()
    email = str(data.get("email", "")).strip()
    address = str(data.get("address", "")).strip()
    payment = data.get("payment")
    items = data.get("items")

    if not all([name, phone, email, address]):
        return jsonify({"error": "Please complete all fields"}), 400

    if payment != "Cash on Delivery":
        return jsonify({"error": "Invalid payment method"}), 400

    if not isinstance(items, list) or not items or len(items) > 20:
        return jsonify({"error": "Invalid cart"}), 400

    verified_items = []
    total = 0

    for item in items:
        if not isinstance(item, dict):
            return jsonify({"error": "Invalid cart item"}), 400

        item_name = item.get("name")
        quantity = item.get("quantity")

        if item_name not in MENU:
            return jsonify({"error": "Unknown menu item"}), 400

        if type(quantity) is not int or not 1 <= quantity <= 20:
            return jsonify({"error": "Invalid item quantity"}), 400

        price = MENU[item_name]
        total += price * quantity
        verified_items.append((item_name, price, quantity))

    connection = get_db()

    try:
        cursor = connection.execute("""
            INSERT INTO orders
            (name, phone, email, address, payment, total)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (name, phone, email, address, payment, total))

        order_id = cursor.lastrowid

        for item_name, price, quantity in verified_items:
            connection.execute("""
                INSERT INTO order_items
                (order_id, item_name, price, quantity)
                VALUES (?, ?, ?, ?)
            """, (order_id, item_name, price, quantity))

        connection.commit()

        session["confirmation_order_id"] = order_id

        return jsonify({
            "message": "Order placed successfully",
            "order_id": order_id
        }), 201

    except sqlite3.Error:
        connection.rollback()
        return jsonify({"error": "Could not save your order"}), 500

    finally:
        connection.close()


@app.route("/order-confirmation")
def order_confirmation():
    order_id = session.get("confirmation_order_id")

    if not order_id:
        return redirect(url_for("home"))

    connection = get_db()

    order = connection.execute("""
        SELECT * FROM orders
        WHERE id = ?
    """, (order_id,)).fetchone()

    items = connection.execute("""
        SELECT item_name, price, quantity
        FROM order_items
        WHERE order_id = ?
    """, (order_id,)).fetchall()

    connection.close()

    if order is None:
        return redirect(url_for("home"))

    return render_template(
        "order_confirmation.html",
        order=order,
        items=items
    )


@app.route("/admin/login", methods=["POST"])
def admin_login():
    username = request.form.get("username", "")
    password = request.form.get("password", "")

    password_hash = ADMIN_PASSWORD_HASH

    password_match = bool(
        password_hash and check_password_hash(password_hash, password)
    )

    
    
    if (
        ADMIN_USERNAME
        and password_hash
        and username == ADMIN_USERNAME
        and password_match
    ):
        session.clear()
        session["admin_logged_in"] = True
        return redirect(url_for("admin_dashboard"))

    flash("Invalid username or password.")
    return redirect(url_for("admin_login_page"))


@limiter.limit("5 per minute")
@app.route("/admin")
def admin_login_page():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin_dashboard"))

    return render_template("admin_login.html")


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login_page"))


@app.route("/admin/update-status/<int:order_id>", methods=["POST"])
def update_order_status(order_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login_page"))

    status = request.form.get("status")

    allowed_statuses = [
        "Pending",
        "Preparing",
        "Ready",
        "Delivered",
        "Cancelled"
    ]

    if status not in allowed_statuses:
        flash("Invalid order status.")
        return redirect(url_for("admin_dashboard"))

    connection = get_db()

    connection.execute("""
        UPDATE orders
        SET status = ?
        WHERE id = ?
    """, (status, order_id))

    connection.commit()
    connection.close()

    flash(f"Order #{order_id} status updated to {status}.")

    return redirect(url_for("admin_dashboard"))


@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login_page"))

    connection = get_db()

    orders = connection.execute("""
    SELECT
        id,
        name,
        phone,
        email,
        address,
        payment,
        total,
        status,
        created_at
    FROM orders
    ORDER BY created_at DESC
""").fetchall()

    order_list = []

    for order in orders:
        items = connection.execute("""
            SELECT item_name, price, quantity
            FROM order_items
            WHERE order_id = ?
        """, (order["id"],)).fetchall()

        order_data = dict(order)
        order_data["items"] = [dict(item) for item in items]

        order_list.append(order_data)

    connection.close()

    return render_template(
        "admin_dashboard.html",
        orders=order_list
    )


# Initialize database when the application starts
init_db()

if __name__ == "__main__":
    app.run(debug=True, port=5050)

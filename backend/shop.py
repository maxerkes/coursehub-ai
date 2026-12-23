from datetime import date
from sqlite3 import Connection

from .config import SHOP_DATE


class ShopError(ValueError):
    """Expected business rule violation."""


def find_customer(db: Connection, email: str):
    if not email or not email.strip():
        raise ShopError("email_required")
    return db.execute(
        "SELECT id, name, email FROM customers WHERE email = ?", (email.strip(),)
    ).fetchone()


def search_courses(db: Connection, query: str):
    # SQLite's default LIKE does not fold Cyrillic case. The catalog has 10 rows.
    term = query.strip().casefold()
    return [row for row in db.execute("SELECT * FROM courses ORDER BY id")
            if term in row["title"].casefold()]


def get_course(db: Connection, course_id: int):
    return db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()


def list_orders(db: Connection, email: str, status: str | None = None):
    customer = find_customer(db, email)
    if customer is None:
        return []
    return db.execute("""
        SELECT o.id, o.course_id, c.title, c.start_date, o.amount, o.status,
               o.created_at, o.progress_pct
        FROM orders o JOIN courses c ON c.id = o.course_id
        WHERE o.customer_id = ? AND (? IS NULL OR o.status = ?)
        ORDER BY o.created_at DESC, o.id DESC
    """, (customer["id"], status, status)).fetchall()


def get_order(db: Connection, email: str, order_id: str):
    for order in list_orders(db, email):
        if order["id"] == order_id:
            return order
    raise ShopError("order_not_found")


def get_refund(db: Connection, email: str, order_id: str):
    get_order(db, email, order_id)
    return db.execute(
        "SELECT order_id, amount, created_at FROM refunds WHERE order_id = ?", (order_id,)
    ).fetchone()


def check_refund_eligibility(db: Connection, email: str, order_id: str) -> int:
    """Return refundable rubles or raise ShopError with a refusal code."""
    order = get_order(db, email, order_id)
    if order["status"] == "cancelled":
        raise ShopError("cancelled")
    if order["status"] == "refunded" or get_refund(db, email, order_id):
        raise ShopError("already_refunded")
    if date.fromisoformat(order["start_date"]) <= SHOP_DATE:
        if date.fromisoformat(order["created_at"]) < date(2026, 12, 1):
            raise ShopError("payment_too_early")
        if order["progress_pct"] >= 30:
            raise ShopError("progress_too_high")
    return order["amount"]


def issue_refund(db: Connection, email: str, order_id: str, reason: str | None = None,
                 *, expected_amount: int | None = None):
    """Internal operation. Acquire the write lock before checking eligibility."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        amount = check_refund_eligibility(db, email, order_id)
        if expected_amount is not None and amount != expected_amount:
            raise ShopError("amount_changed")
        db.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))
        db.execute("""
            INSERT INTO refunds (order_id, amount, created_at, reason)
            VALUES (?, ?, ?, ?)
        """, (order_id, amount, SHOP_DATE.isoformat(),
              (reason or "").strip() or "Причина не указана"))
        return get_refund(db, email, order_id)


def get_certificate(db: Connection, email: str, order_id: str):
    get_order(db, email, order_id)
    return db.execute(
        "SELECT order_id, created_at FROM certificates WHERE order_id = ?", (order_id,)
    ).fetchone()


def issue_certificate(db: Connection, email: str, order_id: str):
    with db:
        db.execute("BEGIN IMMEDIATE")
        existing = get_certificate(db, email, order_id)
        if existing:
            return existing
        order = get_order(db, email, order_id)
        if order["status"] != "paid":
            raise ShopError("not_paid")
        if order["progress_pct"] < 80:
            raise ShopError("insufficient_progress")
        db.execute(
            "INSERT INTO certificates (order_id, created_at) VALUES (?, ?)",
            (order_id, SHOP_DATE.isoformat()),
        )
        return get_certificate(db, email, order_id)

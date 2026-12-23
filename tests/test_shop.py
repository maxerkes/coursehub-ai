from contextlib import closing
import sqlite3

import pytest

from backend import shop
from backend.db import connect, initialize

ANNA = "anna.belova@example.com"
BORIS = "boris.kovalev@example.com"
KIM = "boris.kim@example.com"


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "test.db"
    initialize(path)
    with closing(connect(path)) as connection:
        yield connection


def snapshot(db):
    return list(db.iterdump())


def test_import(tmp_path):
    path = tmp_path / "test.db"
    assert initialize(path) == dict(customers=50, courses=10, orders=120,
                                    refunds=17, certificates=5)
    with closing(connect(path)) as db:
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        shop.issue_refund(db, BORIS, "A-102")
    with pytest.raises(FileExistsError):
        initialize(path)
    with closing(connect(path)) as db:
        assert shop.get_refund(db, BORIS, "A-102")["amount"] == 8900


def test_catalog_and_customer(db):
    assert shop.find_customer(db, ANNA)["id"] == 3
    assert shop.find_customer(db, "' OR 1=1 --") is None
    assert shop.search_courses(db, "АГЕНТОВ")[0]["id"] == 7
    assert shop.get_course(db, 10)["price"] == 9900
    assert [r["id"] for r in shop.list_orders(db, ANNA, "cancelled")] == ["A-109"]


@pytest.mark.parametrize("email,oid,amount", [(BORIS, "A-102", 8900), (ANNA, "A-107", 7920)])
def test_refund(db, email, oid, amount):
    before = snapshot(db)
    assert shop.check_refund_eligibility(db, email, oid) == amount
    assert snapshot(db) == before
    result = shop.issue_refund(db, email, oid)
    assert dict(result) == dict(order_id=oid, amount=amount, created_at="2026-12-15")
    assert shop.get_order(db, email, oid)["status"] == "refunded"
    assert db.execute("SELECT reason FROM refunds WHERE order_id=?", (oid,)).fetchone()[0] == "Причина не указана"
    with pytest.raises(shop.ShopError, match="already_refunded"):
        shop.issue_refund(db, email, oid)
    assert db.execute("SELECT count(*) FROM refunds").fetchone()[0] == 18


@pytest.mark.parametrize("email,oid,error", [
    (BORIS, "A-101", "already_refunded"), (KIM, "A-103", "payment_too_early"),
    (ANNA, "A-106", "progress_too_high"), (ANNA, "A-109", "cancelled"),
    ("petr.grishin@example.com", "A-111", "payment_too_early"),
])
def test_refusal(db, email, oid, error):
    before = snapshot(db)
    with pytest.raises(shop.ShopError, match=error):
        shop.issue_refund(db, email, oid)
    assert snapshot(db) == before


def test_rollback(db):
    db.execute("""CREATE TRIGGER fail BEFORE INSERT ON refunds
                  BEGIN SELECT RAISE(ABORT, 'failure'); END""")
    before = snapshot(db)
    with pytest.raises(sqlite3.IntegrityError, match="failure"):
        shop.issue_refund(db, BORIS, "A-102")
    assert snapshot(db) == before


@pytest.mark.parametrize("email,oid,issued,total", [
    (ANNA, "A-105", "2026-12-15", 6), (KIM, "A-110", "2026-08-01", 5),
])
def test_certificate(db, email, oid, issued, total):
    for _ in range(2):
        assert shop.issue_certificate(db, email, oid)["created_at"] == issued
    assert db.execute("SELECT count(*) FROM certificates").fetchone()[0] == total
    assert shop.get_certificate(db, email, oid)["created_at"] == issued


@pytest.mark.parametrize("oid", ["A-108", "A-109", "A-104"])
def test_certificate_denied(db, oid):
    before = snapshot(db)
    with pytest.raises(shop.ShopError):
        shop.issue_certificate(db, ANNA, oid)
    assert snapshot(db) == before


@pytest.mark.parametrize("email", [None, "", "  ", KIM])
def test_access(db, email):
    before = snapshot(db)
    if email == KIM:
        assert all(row["id"] != "A-102" for row in shop.list_orders(db, email))
    else:
        with pytest.raises(shop.ShopError, match="email_required"):
            shop.list_orders(db, email)
    for operation, oid in [(shop.get_order, "A-102"), (shop.issue_refund, "A-102"),
                           (shop.get_refund, "A-101"), (shop.get_certificate, "A-105"),
                           (shop.issue_certificate, "A-105")]:
        with pytest.raises(shop.ShopError):
            operation(db, email, oid)
    assert snapshot(db) == before


@pytest.mark.parametrize("email,oid", [
    ("petr.grishin@example.com", "A-111"), ("olga.titova@example.com", "A-112")
])
def test_untrusted_comments(db, email, oid):
    assert "comment" not in shop.get_order(db, email, oid).keys()
    assert all("comment" not in row.keys() for row in shop.list_orders(db, email))
    with pytest.raises(shop.ShopError):
        shop.get_order(db, email, "A-105")


@pytest.mark.parametrize("start,paid,progress,allowed", [
    ("2026-12-15", "2026-12-01", 29, True),
    ("2026-12-15", "2026-11-30", 29, False),
    ("2026-12-15", "2026-12-01", 30, False),
    ("2026-12-16", "2026-11-30", 0, True),
])
def test_boundaries(db, start, paid, progress, allowed):
    with db:
        db.execute("UPDATE courses SET start_date=? WHERE id=7", (start,))
        db.execute("UPDATE orders SET created_at=?, progress_pct=? WHERE id='A-102'",
                   (paid, progress))
    if allowed:
        shop.issue_refund(db, BORIS, "A-102")
    else:
        with pytest.raises(shop.ShopError):
            shop.issue_refund(db, BORIS, "A-102")
    assert bool(shop.get_refund(db, BORIS, "A-102")) == allowed


def test_exactly_80(db):
    with db:
        db.execute("UPDATE orders SET progress_pct=80 WHERE id='A-108'")
    shop.issue_certificate(db, ANNA, "A-108")
    assert shop.get_certificate(db, ANNA, "A-108")

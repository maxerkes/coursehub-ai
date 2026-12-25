"""Read-only course and account views, sharing the agent's session and shop."""
from contextlib import closing, contextmanager
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from . import config, db, rag, shop
from .chat import SessionRequest, lookup
from .session import Session

router = APIRouter(prefix="/api")
descriptions = {c.heading: c.text.splitlines() for c in rag.sections() if c.source == "courses"}


def course(row, details=False):
    lines = [s.removeprefix("- ") for s in descriptions.get(row["title"], []) if s.strip()]
    summary = next((s.removeprefix("Программа: ") for s in lines if s.startswith("Программа: ")), "")
    item = dict(row, summary=summary)
    if details:
        item["details"] = lines
    return item


@router.get("/courses")
def catalog():
    with closing(db.connect(config.DB_PATH)) as conn:
        return [course(row) for row in shop.search_courses(conn, "")]


@router.get("/courses/{course_id}")
def course_details(course_id: int):
    if not 0 < course_id < 2**63:
        raise HTTPException(404, "Course not found")
    with closing(db.connect(config.DB_PATH)) as conn:
        row = shop.get_course(conn, course_id)
        if not row:
            raise HTTPException(404, "Course not found")
        return course(row, True)


def current(request: Request, response: Response, x_session_id: Annotated[str, Header()]):
    if request.query_params:
        raise HTTPException(422, "Query parameters are not supported")
    response.headers["Cache-Control"] = "no-store"
    return lookup(SessionRequest(session_id=x_session_id))


Active = Annotated[Session, Depends(current)]


@router.get("/conversation")
def conversation(session: Active):
    with session.lock:
        pending = session.active_pending()
        return dict(turns=list(session.turns), mode=session.mode or config.DOC_MODE,
                    confirmation=pending.card() if pending else None)


class ConversationMode(BaseModel):
    mode: Literal["full_context", "rag"]


@router.post("/conversation/reset")
def reset_conversation(body: ConversationMode, session: Active):
    with session.lock:
        session.history.clear()
        session.turns.clear()
        session.pending = None
        session.mode = body.mode
        return {"mode": session.mode}


def customer(conn, session):
    if not session.email:
        return None
    row = shop.find_customer(conn, session.email)
    if not row or row["id"] != session.customer_id:
        raise HTTPException(401, "Session identity changed")
    return {"name": row["name"], "email": row["email"]}


def profile(conn, session):
    return {"customer": customer(conn, session), "shop_date": config.SHOP_DATE}


@router.get("/session")
def read_session(session: Active):
    with session.lock, closing(db.connect(config.DB_PATH)) as conn:
        return profile(conn, session)


class Identity(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    email: str | None = Field(max_length=254, min_length=3, pattern=r"^[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}$")


@router.post("/session/identify")
def identify(body: Identity, session: Active):
    with session.lock, closing(db.connect(config.DB_PATH)) as conn:
        if body.email is None:
            session.history.clear()
            session.turns.clear()
            session.email = session.customer_id = session.pending = None
        else:
            try:
                session.identify(conn, body.email)
            except shop.ShopError as exc:
                raise HTTPException(422, "Unknown email") from exc
        return profile(conn, session)


@contextmanager
def account(session):
    with session.lock, closing(db.connect(config.DB_PATH)) as conn:
        if not customer(conn, session):
            raise HTTPException(401, "Email required")
        yield conn


def certificates(conn, session):
    return [dict(row) for row in conn.execute("""
        SELECT c.order_id, c.created_at, o.course_id, k.title
        FROM certificates c JOIN orders o ON o.id = c.order_id
        JOIN courses k ON k.id = o.course_id
        WHERE o.customer_id = ? ORDER BY c.created_at DESC
    """, (session.customer_id,))]


@router.get("/me/certificates")
def my_certificates(session: Active):
    with account(session) as conn:
        return certificates(conn, session)


@router.get("/me/orders")
def my_orders(session: Active):
    with account(session) as conn:
        certs = {c["order_id"]: c["created_at"] for c in certificates(conn, session)}
        orders = []
        for row in shop.list_orders(conn, session.email):
            refund = shop.get_refund(conn, session.email, row["id"]) if row["status"] == "refunded" else None
            orders.append(dict(row, certificate_date=certs.get(row["id"]),
                               refund=dict(refund) if refund else None))
        return orders


@router.get("/me/overview")
def overview(session: Active):
    with account(session) as conn:
        orders = [dict(o) for o in shop.list_orders(conn, session.email)]
        paid = [o for o in orders if o["status"] == "paid"]
        mean = round(sum(o["progress_pct"] for o in paid) / len(paid), 1) if paid else None
        return dict(course_count=len({o["course_id"] for o in paid}),
                    order_count=len(orders), certificate_count=len(certificates(conn, session)),
                    progress=mean, recent=orders[:3])

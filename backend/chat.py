from contextlib import closing

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import agent, config, db, shop
from .session import Session

router = APIRouter(prefix="/api")
sessions: dict[str, Session] = {}


class SessionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    session_id: str


class ChatRequest(SessionRequest):
    message: str = Field(min_length=1, max_length=4000)


def lookup(request):
    if request.session_id not in sessions:
        raise HTTPException(404, "Session not found")
    return sessions[request.session_id]


@router.post("/sessions")
def create_session():
    session = Session()
    sessions[session.id] = session
    return {"session_id": session.id}


@router.post("/chat")
def chat(request: ChatRequest):
    session = lookup(request)
    with session.lock, closing(db.connect(config.DB_PATH)) as connection:
        return agent.run(connection, session, request.message)


def resolve(request, operation_id, confirm):
    session = lookup(request)
    with session.lock, closing(db.connect(config.DB_PATH)) as connection:
        try:
            return session.resolve(connection, operation_id, confirm)
        except shop.ShopError as exc:
            raise HTTPException(409, str(exc)) from None


@router.post("/confirmations/{id}/confirm")
def confirm(id: str, request: SessionRequest):
    return resolve(request, id, True)


@router.post("/confirmations/{id}/cancel")
def cancel(id: str, request: SessionRequest):
    return resolve(request, id, False)

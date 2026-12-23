import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import verify_api_key
from app.config import get_api_keys
from app.database import (
    Base,
    ChatSession,
    Message,
    SessionLocal,
    User,
    engine,
    get_db,
    seed_users,
)
from app.llm import LLMClient, LLMError, get_llm

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_users(db, get_api_keys())
    yield


app = FastAPI(title="AI Backend", lifespan=lifespan)
# Every route on this router requires a valid key.
chat_router = APIRouter(dependencies=[Depends(verify_api_key)])


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    session_id: str
    reply: str


def get_own_session(db: Session, session_id: str, user: User) -> ChatSession:
    session = db.get(ChatSession, session_id)
    # Another user's session also gives 404, so its existence is not revealed.
    if session is None or session.user_id != user.id:
        raise HTTPException(404, "Session not found")
    return session


def get_history(db: Session, session_id: str) -> list[dict[str, str]]:
    query = select(Message).where(Message.session_id == session_id).order_by(Message.id)
    return [{"role": m.role, "content": m.content} for m in db.scalars(query)]


@app.exception_handler(LLMError)
def llm_error_handler(request: Request, exc: LLMError):
    logger.error("LLM call failed: %s", exc)
    return JSONResponse({"detail": "LLM service unavailable"}, status_code=502)


@app.get("/health")
def health():
    return {"status": "ok"}


@chat_router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    user: User = Depends(verify_api_key),
    db: Session = Depends(get_db),
    llm: LLMClient = Depends(get_llm),
):
    if body.session_id:
        session_id = get_own_session(db, body.session_id, user).id
        history = get_history(db, session_id)
    else:
        session_id, history = str(uuid.uuid4()), []

    question = {"role": "user", "content": body.message}
    reply = llm.reply(history + [question]) # nothing is saved if this fails

    if not body.session_id:
        db.add(ChatSession(id=session_id, user_id=user.id))
    db.add(Message(session_id=session_id, **question))
    db.add(Message(session_id=session_id, role="assistant", content=reply))
    db.commit()
    return ChatResponse(session_id=session_id, reply=reply)


@chat_router.get("/sessions/{session_id}")
def read_session(
    session_id: str,
    user: User = Depends(verify_api_key),
    db: Session = Depends(get_db),
):
    get_own_session(db, session_id, user)
    return {"session_id": session_id, "messages": get_history(db, session_id)}


@chat_router.get("/usage")
def usage(user: User = Depends(verify_api_key)):
    return {"user": user.name, "request_count": user.request_count}


app.include_router(chat_router)
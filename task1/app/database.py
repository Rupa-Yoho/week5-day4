import hashlib

from sqlalchemy import ForeignKey, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import get_database_url


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    key_hash: Mapped[str] = mapped_column(unique=True)
    request_count: Mapped[int] = mapped_column(default=0)


class ChatSession(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("sessions.id"))
    role: Mapped[str]
    content: Mapped[str]


engine = create_engine(get_database_url(), connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(engine)


def get_db():
    with SessionLocal() as db:
        yield db


def hash_key(key: str) -> str:
    # Plain SHA-256 is enough for long random keys (not for human passwords).
    return hashlib.sha256(key.encode()).hexdigest()


def seed_users(db: Session, api_keys: dict[str, str]) -> None:
    """Insert or update one row per user. Only the hash is stored."""
    for name, key in api_keys.items():
        user = db.scalar(select(User).where(User.name == name))
        if user is None:
            db.add(User(name=name, key_hash=hash_key(key)))
        else:
            user.key_hash = hash_key(key)
    db.commit()
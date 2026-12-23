import secrets

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_api_keys
from app.database import User, get_db, hash_key

api_key_header = APIKeyHeader(name="x-api-key", auto_error=False)


def verify_api_key(
    api_key: str | None = Security(api_key_header),
    db: Session = Depends(get_db),
) -> User:
    if not api_key:
        raise HTTPException(401, "Missing API key")

    # 1. Compare with the .env keys. Bytes, so non-ASCII input cannot raise,
    # and no early exit, so timing does not reveal which key matched.
    matched = False
    for stored in get_api_keys().values():
        matched |= secrets.compare_digest(api_key.encode(), stored.encode())

    # 2. Look up the user by hash in the database.
    user = db.scalar(select(User).where(User.key_hash == hash_key(api_key)))
    if not matched or user is None:
        raise HTTPException(403, "Invalid API key")

    # 3. Count the request in SQL, so concurrent requests are not lost.
    db.execute(
        update(User).where(User.id == user.id).values(request_count=User.request_count + 1)
    )
    db.commit()
    db.refresh(user)
    return user
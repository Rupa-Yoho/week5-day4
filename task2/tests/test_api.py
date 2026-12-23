from sqlalchemy import select

from app.database import User


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_missing_key_returns_401(client):
    assert client.post("/chat", json={"message": "hi"}).status_code == 401


def test_wrong_key_returns_403(client):
    response = client.post("/chat", json={"message": "hi"}, headers={"x-api-key": "wrong"})
    assert response.status_code == 403


def test_valid_key_returns_200_and_counts_per_key(client, alice, bob):
    assert client.get("/usage", headers=alice).json()["request_count"] == 1
    response = client.get("/usage", headers=alice)
    assert response.status_code == 200
    assert response.json() == {"user": "alice", "request_count": 2}
    assert client.get("/usage", headers=bob).json()["request_count"] == 1


def test_keys_are_stored_hashed(session_factory):
    with session_factory() as db:
        users = db.scalars(select(User)).all()
    assert len(users) == 2
    assert all(len(u.key_hash) == 64 and "test-" not in u.key_hash for u in users)


def test_empty_message_fails_validation(client, alice):
    assert client.post("/chat", json={"message": ""}, headers=alice).status_code == 422


def test_chat_success_with_mocked_llm(client, fake_llm, alice):
    first = client.post("/chat", json={"message": "hi"}, headers=alice)
    assert first.status_code == 200
    assert first.json()["reply"] == "mocked reply"

    session_id = first.json()["session_id"]
    client.post("/chat", json={"message": "again", "session_id": session_id}, headers=alice)
    assert [m["content"] for m in fake_llm.calls[-1]] == ["hi", "mocked reply", "again"]

    history = client.get(f"/sessions/{session_id}", headers=alice).json()["messages"]
    assert len(history) == 4


def test_unknown_session_returns_404(client, alice):
    assert client.get("/sessions/nope", headers=alice).status_code == 404


def test_other_users_session_returns_404(client, alice, bob):
    session_id = client.post("/chat", json={"message": "hi"}, headers=alice).json()["session_id"]
    assert client.get(f"/sessions/{session_id}", headers=bob).status_code == 404


def test_llm_error_handler_returns_502(client, fake_llm, alice):
    fake_llm.fail = True
    response = client.post("/chat", json={"message": "hi"}, headers=alice)
    assert response.status_code == 502
    assert response.json() == {"detail": "LLM service unavailable"}
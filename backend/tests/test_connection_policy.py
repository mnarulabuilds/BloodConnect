from unittest.mock import AsyncMock

import pytest
from bson import ObjectId
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError

from app.config import LOCAL_CORS_ORIGINS, get_settings
from app.dependencies import get_current_user, get_optional_user
from app.schemas import UpdateProfileBody, UpdateRequestBody
from app.socketio_events import create_socket_server, register_socket_events
from app.utils.security import create_access_token


@pytest.mark.parametrize("key,value", [("MONGODB_URI", ""), ("JWT_SECRET", " "), ("JWT_SECRET", "weak")])
def test_production_config_rejects_missing_values(monkeypatch, key, value):
    monkeypatch.setenv("APP_ENV", " Production ")
    monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match=key):
        get_settings()


def test_explicit_origins(monkeypatch):
    monkeypatch.setenv("CORS_ORIGIN", "https://example.org, ")
    get_settings.cache_clear()
    assert get_settings()["CORS_ORIGINS"] == ["https://example.org", *LOCAL_CORS_ORIGINS]
    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "production")
    assert get_settings()["CORS_ORIGINS"] == ["https://example.org"]


@pytest.mark.parametrize("model,field", [(UpdateRequestBody, "contact"), (UpdateProfileBody, "phone")])
def test_optional_phone(model, field):
    assert getattr(model(**{field: "1234567890"}), field) == "1234567890"
    with pytest.raises(ValidationError):
        model(**{field: "invalid"})


def test_optional_credentials_and_verified_route(monkeypatch, mongo_client):
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "true")
    get_settings.cache_clear()

    def bearer(token):
        return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    assert get_optional_user(None) is None
    assert get_optional_user(bearer("invalid")) is None
    for identity in ["invalid", str(ObjectId())]:
        assert get_optional_user(bearer(create_access_token(identity))) is None
    uid = mongo_client.users.insert_one({"emailVerified": False}).inserted_id
    credentials = bearer(create_access_token(uid))
    assert get_optional_user(credentials)["id"] == str(uid)
    with pytest.raises(HTTPException) as exc:
        get_current_user(credentials)
    assert exc.value.status_code == 403


async def test_chat_membership_and_session_lifecycle(monkeypatch, mongo_client):
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "true")
    get_settings.cache_clear()
    sio = create_socket_server()
    register_socket_events(sio)
    handlers = sio.handlers["/"]
    sio.get_session = AsyncMock(side_effect=KeyError)
    sio.save_session = AsyncMock()
    sio.enter_room = AsyncMock()
    sio.emit = AsyncMock()
    uid = ObjectId()
    auth = {"token": create_access_token(uid)}
    for invalid in [None, ["wrong"], {"token": 123}, {"token": "invalid"}, auth]:
        assert await handlers["connect"]("s", {}, invalid) is False
    mongo_client.users.insert_one({"_id": uid, "emailVerified": False})
    assert await handlers["connect"]("s", {}, auth) is False
    sio.save_session.assert_not_awaited()
    mongo_client.users.update_one({"_id": uid}, {"$set": {"emailVerified": True}})
    await handlers["connect"]("s", {}, auth)
    sio.save_session.assert_awaited_once_with("s", {"userId": str(uid)})
    join = handlers["join_chat"]
    room = str(mongo_client.chats.insert_one({"participants": [uid]}).inserted_id)
    await handlers["disconnect"]("s")
    await join("s", room)
    for session, chat in [({}, room), ({"userId": "other"}, room), ({"userId": str(uid)}, [])]:
        sio.get_session = AsyncMock(return_value=session)
        await join("s", chat)
    sio.enter_room.assert_not_awaited()
    assert sio.emit.await_count == 3
    await join("s", room)
    sio.enter_room.assert_awaited_once_with("s", room)
    await handlers["disconnect"]("s")


async def test_combined_headers_preserve_payload_and_pass_through_websockets():
    from app.main import CombinedSecurityHeaders

    async def app(scope, receive, send):
        if scope["type"] == "websocket":
            await send({"type": "websocket.accept"})
            return
        await send({"type": "http.response.start", "status": 200, "headers": [(b"x-test", b"1")]})
        await send({"type": "http.response.body", "body": b"ok"})

    send = AsyncMock()
    middleware = CombinedSecurityHeaders(app)
    await middleware({"type": "http"}, AsyncMock(), send)
    headers = dict(send.await_args_list[0].args[0]["headers"])
    assert headers[b"x-test"] == b"1"
    assert headers[b"x-frame-options"] == b"DENY"
    assert headers[b"x-content-type-options"] == b"nosniff"
    send.assert_awaited_with({"type": "http.response.body", "body": b"ok"})
    await middleware({"type": "websocket"}, AsyncMock(), send)
    send.assert_awaited_with({"type": "websocket.accept"})

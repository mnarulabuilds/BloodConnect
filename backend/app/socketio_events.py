import logging

import socketio
from bson import ObjectId

from app.config import get_settings
from app.db import get_db
from app.services.donor_eligibility import is_email_verified
from app.utils.mongo_helpers import is_valid_object_id
from app.utils.security import decode_access_token

logger = logging.getLogger("bloodconnect.socket")


def create_socket_server() -> socketio.AsyncServer:
    settings = get_settings()
    is_dev = settings["APP_ENV"] in ("development", "test")
    cors_origins = "*" if is_dev else settings["CORS_ORIGINS"]
    kwargs: dict = {
        "async_mode": "asgi",
        "cors_allowed_origins": cors_origins,
        "logger": False,
        "engineio_logger": False,
    }
    redis_url = settings.get("REDIS_URL")
    if redis_url:
        kwargs["client_manager"] = socketio.AsyncRedisManager(redis_url)
    return socketio.AsyncServer(**kwargs)


def register_socket_events(sio: socketio.AsyncServer) -> None:
    @sio.event
    async def connect(sid, environ, auth):
        token = auth.get("token") if isinstance(auth, dict) else None
        if not isinstance(token, str) or not token.strip():
            return False
        try:
            payload = decode_access_token(token)
            user = get_db().users.find_one({"_id": ObjectId(payload["id"])}, {"_id": 1, "emailVerified": 1})
            if not user:
                return False
            if get_settings()["REQUIRE_EMAIL_VERIFICATION"] and not is_email_verified(user):
                return False
            await sio.save_session(sid, {"userId": payload["id"]})
            logger.info("User connected")
        except Exception:
            return False

    @sio.event
    async def disconnect(sid):
        try:
            await sio.get_session(sid)
        except KeyError:
            return

    @sio.on("join_chat")
    async def join_chat(sid, chat_id):
        try:
            session = await sio.get_session(sid)
        except KeyError:
            return
        user_id = (session or {}).get("userId")
        if not user_id:
            await sio.emit("error", {"error": "Not authorized to join this chat"}, to=sid)
            return
        if not isinstance(chat_id, str) or not is_valid_object_id(chat_id):
            await sio.emit("error", {"error": "Invalid chat ID"}, to=sid)
            return
        chat = get_db().chats.find_one({"_id": ObjectId(chat_id)})
        participants = [str(p) for p in chat.get("participants", [])] if chat else []
        if not chat or user_id not in participants:
            await sio.emit("error", {"error": "Not authorized to join this chat"}, to=sid)
            return
        await sio.enter_room(sid, chat_id)

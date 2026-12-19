import base64
import binascii
import re
from datetime import datetime, timezone

from fastapi import HTTPException

from app.config import BLOOD_GROUPS
from app.db import get_db

MAX_AVATAR_LENGTH = 400_000
ALLOWED_AVATAR_MIME = {
    "image/jpeg": (b"\xff\xd8\xff",),
    "image/jpg": (b"\xff\xd8\xff",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/gif": (b"GIF87a", b"GIF89a"),
    "image/webp": (b"RIFF",),
}
AVATAR_DATA_URL_RE = re.compile(r"^data:(image/(?:jpeg|jpg|png|gif|webp));base64,([A-Za-z0-9+/=\s]+)$", re.IGNORECASE)


def _validate_avatar(avatar: str) -> None:
    if not avatar:
        return
    if len(avatar) > MAX_AVATAR_LENGTH:
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar image is too large"})

    lowered = avatar.lower()
    if "svg" in lowered or "script" in lowered or lowered.startswith("data:text/") or "javascript:" in lowered:
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar must be a JPEG, PNG, GIF, or WebP image"})

    match = AVATAR_DATA_URL_RE.match(avatar.strip())
    if not match:
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar must be a JPEG, PNG, GIF, or WebP image"})

    mime = match.group(1).lower()
    try:
        payload = base64.b64decode(match.group(2), validate=False)
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar image data is invalid"}) from None

    signatures = ALLOWED_AVATAR_MIME.get(mime)
    if not signatures or not any(payload.startswith(sig) for sig in signatures):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar image content does not match its type"})
    if mime == "image/webp" and payload[8:12] != b"WEBP":
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar image content does not match its type"})
    if payload.lstrip()[:1] in (b"<", b"{") or b"<svg" in payload[:256].lower() or b"<script" in payload[:256].lower():
        raise HTTPException(status_code=400, detail={"success": False, "error": "Avatar must be a JPEG, PNG, GIF, or WebP image"})


def apply_profile_updates(user: dict, fields: dict) -> dict:
    update_data: dict = {}

    for key in (
        "name",
        "email",
        "phone",
        "location",
        "avatar",
        "isAvailable",
        "role",
        "bloodGroup",
        "notificationsEnabled",
        "hospitalLicense",
    ):
        if key in fields:
            update_data[key] = fields[key]

    if "email" in update_data:
        normalized = str(update_data["email"]).lower()
        existing = get_db().users.find_one({"email": normalized, "_id": {"$ne": user["_id"]}})
        if existing:
            raise HTTPException(status_code=400, detail={"success": False, "error": "Email already in use"})
        update_data["email"] = normalized
        if normalized != user.get("email"):
            update_data["emailVerified"] = False

    if "role" in update_data:
        new_role = update_data["role"]
        if new_role not in ("donor", "hospital"):
            raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid role"})
        blood_group = update_data.get("bloodGroup", user.get("bloodGroup"))
        if new_role == "donor" and not blood_group:
            raise HTTPException(
                status_code=400,
                detail={"success": False, "error": "Donors must specify a blood group"},
            )
        if new_role == "hospital":
            update_data.pop("bloodGroup", None)
            update_data["hospitalVerified"] = False
            update_data["verificationStatus"] = "unsubmitted"
        if new_role == "donor":
            update_data["hospitalVerified"] = False

    if "bloodGroup" in update_data and update_data["bloodGroup"] not in BLOOD_GROUPS:
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid blood group"})

    if "avatar" in update_data:
        avatar = update_data["avatar"] or ""
        _validate_avatar(avatar)

    if "isAvailable" in update_data and update_data["isAvailable"]:
        next_eligible = user.get("nextEligibleDate")
        if next_eligible and next_eligible > datetime.now(timezone.utc):
            raise HTTPException(status_code=400, detail={"success": False, "error": "You are still in the donation recovery period"})

    if "latitude" in fields and "longitude" in fields:
        if fields["latitude"] is not None and fields["longitude"] is not None:
            update_data["coordinates"] = {
                "type": "Point",
                "coordinates": [float(fields["longitude"]), float(fields["latitude"])],
            }

    return update_data

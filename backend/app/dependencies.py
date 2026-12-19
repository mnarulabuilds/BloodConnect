from bson import ObjectId
from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.requests import Request

from app.config import get_settings
from app.db import get_db
from app.services.donor_eligibility import is_email_verified, maybe_restore_availability
from app.utils.security import decode_access_token

security = HTTPBearer(auto_error=False)


def _load_user(user_id: str) -> dict | None:
    if not ObjectId.is_valid(user_id):
        return None
    user = get_db().users.find_one({"_id": ObjectId(user_id)})
    if not user:
        return None
    user = maybe_restore_availability(user)
    user["id"] = str(user["_id"])
    return user


def email_verification_required(user: dict) -> bool:
    return bool(get_settings()["REQUIRE_EMAIL_VERIFICATION"]) and not is_email_verified(user)


def _authenticate(credentials: HTTPAuthorizationCredentials | None, *, require_verified: bool) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail={"success": False, "error": "Not authorized to access this route"})

    try:
        payload = decode_access_token(credentials.credentials)
    except Exception:
        raise HTTPException(status_code=401, detail={"success": False, "error": "Not authorized to access this route"})

    user = _load_user(payload.get("id", ""))
    if not user:
        raise HTTPException(status_code=401, detail={"success": False, "error": "User no longer exists"})
    if require_verified and email_verification_required(user):
        raise HTTPException(
            status_code=403,
            detail={
                "success": False,
                "error": "Please verify your email address",
                "code": "EMAIL_NOT_VERIFIED",
            },
        )
    return user


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
    return _authenticate(credentials, require_verified=True)


def get_current_user_allow_unverified(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
    return _authenticate(credentials, require_verified=False)


def get_optional_user(credentials: HTTPAuthorizationCredentials | None = Depends(security)):
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = decode_access_token(credentials.credentials)
    except Exception:
        return None
    return _load_user(payload.get("id", ""))


def require_admin(user=Depends(get_current_user)):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail={"success": False, "error": "Admin access required"})
    return user


def http_exception_handler(_request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": str(exc.detail)})

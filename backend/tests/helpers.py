from datetime import datetime, timezone

from bson import ObjectId

from app.utils.security import create_access_token, hash_password


def auth_header(user_id: ObjectId) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(user_id)}"}


def donor_doc(email: str, blood_group: str = "A+", **overrides) -> tuple[ObjectId, dict]:
    uid = ObjectId()
    doc = {
        "_id": uid,
        "name": email.split("@")[0],
        "email": email,
        "password": hash_password("Password1"),
        "phone": "1234567890",
        "location": "City",
        "role": "donor",
        "bloodGroup": blood_group,
        "isAvailable": True,
        "isMedicalHistoryClear": True,
        "emailVerified": True,
        "nextEligibleDate": datetime.now(timezone.utc),
        "notificationsEnabled": True,
        "blockedUsers": [],
    }
    doc.update(overrides)
    return uid, doc


def hospital_doc(email: str, **overrides) -> tuple[ObjectId, dict]:
    uid = ObjectId()
    doc = {
        "_id": uid,
        "name": email.split("@")[0],
        "email": email,
        "password": hash_password("Password1"),
        "phone": "1234567890",
        "location": "City",
        "role": "hospital",
        "emailVerified": True,
        "hospitalVerified": True,
        "blockedUsers": [],
    }
    doc.update(overrides)
    return uid, doc

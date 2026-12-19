from datetime import datetime, timezone

from app.db import get_db
from app.services.blood_compat import compatible_donor_groups


def is_email_verified(user: dict) -> bool:
    # Legacy documents without the flag remain eligible.
    return user.get("emailVerified", True) is True


def restore_expired_cooldowns() -> None:
    now = datetime.now(timezone.utc)
    get_db().users.update_many(
        {
            "role": "donor",
            "isAvailable": False,
            "lastDonationDate": {"$exists": True},
            "nextEligibleDate": {"$lte": now},
        },
        {"$set": {"isAvailable": True}},
    )


def maybe_restore_availability(user: dict) -> dict:
    if user.get("role") != "donor":
        return user
    next_eligible = user.get("nextEligibleDate")
    if not next_eligible:
        return user
    if getattr(next_eligible, "tzinfo", None) is None:
        next_eligible = next_eligible.replace(tzinfo=timezone.utc)
    if next_eligible <= datetime.now(timezone.utc) and user.get("isAvailable") is False and user.get("lastDonationDate"):
        get_db().users.update_one({"_id": user["_id"]}, {"$set": {"isAvailable": True}})
        user["isAvailable"] = True
    return user


def eligible_donor_filter(
    *,
    blood_group: str | None = None,
    compatible_with: str | None = None,
    exclude_user_id=None,
) -> dict:
    filt: dict = {
        "role": "donor",
        "isAvailable": True,
        "nextEligibleDate": {"$lte": datetime.now(timezone.utc)},
        "isMedicalHistoryClear": True,
        "$or": [{"emailVerified": True}, {"emailVerified": {"$exists": False}}],
    }
    groups = compatible_donor_groups(compatible_with) if compatible_with else None
    if groups:
        filt["bloodGroup"] = {"$in": groups}
    elif blood_group:
        filt["bloodGroup"] = blood_group
    if exclude_user_id is not None:
        filt["_id"] = {"$ne": exclude_user_id}
    return filt

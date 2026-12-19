from datetime import datetime
from math import atan2, cos, radians, sin, sqrt
from typing import Any

from bson import ObjectId


def is_valid_object_id(value: str | None) -> bool:
    if not value:
        return False
    try:
        ObjectId(value)
        return True
    except Exception:
        return False


def serialize_doc(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    out: dict[str, Any] = {}
    for key, value in doc.items():
        if key == "_id":
            out["_id"] = str(value)
            continue
        if isinstance(value, ObjectId):
            out[key] = str(value)
        elif isinstance(value, datetime):
            out[key] = value.isoformat()
        elif isinstance(value, dict):
            out[key] = serialize_doc(value)
        elif isinstance(value, list):
            out[key] = [
                serialize_doc(item) if isinstance(item, dict) else str(item) if isinstance(item, ObjectId) else item
                for item in value
            ]
        else:
            out[key] = value
    return out


def coarsen_coordinates(coordinates: dict[str, Any] | None) -> dict[str, Any] | None:
    if not coordinates:
        return None
    values = coordinates.get("coordinates") or []
    if len(values) < 2 or values[0] is None or values[1] is None:
        return None
    return {
        "type": "Point",
        "coordinates": [round(float(values[0]), 2), round(float(values[1]), 2)],
    }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    return radius * 2 * atan2(sqrt(a), sqrt(1 - a))


ALLOWED_DONOR_SELECT = {
    "name",
    "bloodGroup",
    "location",
    "isAvailable",
    "coordinates",
    "avatar",
    "role",
    "createdAt",
}

DONOR_PUBLIC_FIELDS = (
    *ALLOWED_DONOR_SELECT,
    "distanceKm",
    "phone",
)


def default_donor_projection(extra_fields: set[str] | None = None) -> dict[str, int]:
    fields = set(ALLOWED_DONOR_SELECT) | {"phone"}
    if extra_fields:
        fields &= extra_fields | {"phone"}
    projection = {field: 1 for field in fields}
    projection["_id"] = 1
    projection["coordinates"] = 1
    return projection


def donor_public(
    user: dict[str, Any],
    *,
    include_phone: bool = False,
    viewer_coords: tuple[float, float] | None = None,
) -> dict[str, Any]:
    serialized = serialize_doc(user) or {}
    coarse = coarsen_coordinates(user.get("coordinates"))
    public: dict[str, Any] = {
        "_id": serialized.get("_id"),
        "name": f"Donor ({serialized.get('bloodGroup') or 'Unknown'})",
        "bloodGroup": serialized.get("bloodGroup"),
        "location": serialized.get("location"),
        "isAvailable": serialized.get("isAvailable", True),
        "avatar": serialized.get("avatar", ""),
        "role": serialized.get("role"),
        "createdAt": serialized.get("createdAt"),
    }
    if coarse:
        public["coordinates"] = coarse
    if include_phone and serialized.get("phone"):
        public["phone"] = serialized["phone"]
        public["name"] = serialized.get("name") or public["name"]
    if viewer_coords and coarse:
        lng, lat = coarse["coordinates"]
        public["distanceKm"] = round(haversine_km(viewer_coords[0], viewer_coords[1], lat, lng), 1)
    return {key: value for key, value in public.items() if value is not None}


def requestor_public(user: dict[str, Any] | None) -> dict[str, str] | None:
    if not user:
        return None
    return {"_id": str(user["_id"]), "name": user.get("name", "Unknown")}


def user_public(user: dict[str, Any]) -> dict[str, Any]:
    coords = user.get("coordinates") or {}
    coord_values = coords.get("coordinates") or [None, None]
    return {
        "id": str(user["_id"]),
        "name": user.get("name"),
        "email": user.get("email"),
        "bloodGroup": user.get("bloodGroup"),
        "role": user.get("role"),
        "phone": user.get("phone"),
        "location": user.get("location"),
        "avatar": user.get("avatar", ""),
        "isAvailable": user.get("isAvailable", True),
        "lastDonationDate": user.get("lastDonationDate"),
        "nextEligibleDate": user.get("nextEligibleDate"),
        "isMedicalHistoryClear": user.get("isMedicalHistoryClear", False),
        "emailVerified": user.get("emailVerified", True),
        "hospitalVerified": user.get("hospitalVerified", False),
        "verificationStatus": user.get("verificationStatus"),
        "acceptedTerms": user.get("acceptedTerms", False),
        "notificationsEnabled": user.get("notificationsEnabled", True),
        "latitude": coord_values[1] if len(coord_values) > 1 else None,
        "longitude": coord_values[0] if len(coord_values) > 0 else None,
    }

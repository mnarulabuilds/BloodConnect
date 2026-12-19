from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.config import BLOOD_GROUPS
from app.db import get_db
from app.dependencies import get_current_user
from app.rate_limit import limiter, public_api_limit
from app.services.donor_eligibility import eligible_donor_filter, restore_expired_cooldowns
from app.utils.mongo_helpers import (
    ALLOWED_DONOR_SELECT,
    default_donor_projection,
    donor_public,
)

router = APIRouter(prefix="/api/donors", tags=["donors"])

ALLOWED_SORT = {"createdAt", "name", "bloodGroup", "location"}
MAX_RADIUS_KM = 100


def _viewer_coords(user: dict) -> tuple[float, float] | None:
    coords = (user.get("coordinates") or {}).get("coordinates") or []
    if len(coords) >= 2 and coords[0] is not None and coords[1] is not None:
        return float(coords[1]), float(coords[0])
    return None


def _can_see_phone(viewer: dict, donor_id) -> bool:
    if viewer["_id"] == donor_id:
        return True
    db = get_db()
    chat = db.chats.find_one({"participants": {"$all": [viewer["_id"], donor_id]}})
    if chat:
        return True
    accepted = db.bloodrequests.find_one(
        {
            "donor": donor_id,
            "status": {"$in": ["accepted", "completed"]},
            "$or": [{"requestor": viewer["_id"]}, {"donor": viewer["_id"]}],
        }
    )
    return accepted is not None


@router.get("/stats")
@limiter.limit(public_api_limit())
def get_donor_stats(request: Request, user=Depends(get_current_user)):
    restore_expired_cooldowns()
    db = get_db()
    eligibility = eligible_donor_filter()
    donor_count = db.users.count_documents(eligibility)
    saved_count = db.bloodrequests.count_documents({"status": "completed"})
    urgent_count = db.bloodrequests.count_documents({"status": {"$in": ["open", "accepted"]}, "urgency": {"$in": ["Urgent", "Critical"]}})
    pipeline = [{"$match": eligibility}, {"$group": {"_id": "$bloodGroup", "count": {"$sum": 1}}}]
    group_stats = [{"group": row["_id"], "count": row["count"]} for row in db.users.aggregate(pipeline)]
    return {
        "success": True,
        "totalDonors": donor_count,
        "totalSaved": saved_count,
        "urgentCount": urgent_count,
        "groupStats": group_stats,
    }


@router.get("")
@limiter.limit(public_api_limit())
def get_donors(
    request: Request,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    bloodGroup: str | None = None,
    compatibleWith: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    radius: float | None = 25,
    select: str | None = None,
    sort: str | None = None,
    user=Depends(get_current_user),
):
    restore_expired_cooldowns()
    db = get_db()
    bg = bloodGroup if bloodGroup in BLOOD_GROUPS else None
    needed = compatibleWith if compatibleWith in BLOOD_GROUPS else None
    filt = eligible_donor_filter(blood_group=bg, compatible_with=needed)

    geo_requested = latitude is not None and longitude is not None
    if geo_requested:
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid coordinates"})
        max_km = min(MAX_RADIUS_KM, max(1, radius or 25))
        filt["coordinates"] = {
            "$near": {
                "$geometry": {"type": "Point", "coordinates": [longitude, latitude]},
                "$maxDistance": max_km * 1000,
            }
        }

    selected_fields: set[str] | None = None
    if select:
        fields = {f.strip() for f in select.split(",") if f.strip() in ALLOWED_DONOR_SELECT}
        if fields:
            selected_fields = fields

    projection = default_donor_projection(selected_fields)

    sort_spec = [("createdAt", -1)]
    if sort and not geo_requested:
        parsed = []
        for token in sort.split(","):
            token = token.strip()
            if not token:
                continue
            direction = -1 if token.startswith("-") else 1
            field = token.lstrip("-")
            if field in ALLOWED_SORT:
                parsed.append((field, direction))
        if parsed:
            sort_spec = parsed

    skip = (page - 1) * limit
    viewer_coords = (latitude, longitude) if geo_requested else _viewer_coords(user)

    try:
        cursor = db.users.find(filt, projection)
        if not geo_requested:
            cursor = cursor.sort(sort_spec)
        docs = list(cursor.skip(skip).limit(limit))
        total = db.users.count_documents({k: v for k, v in filt.items() if k != "coordinates"} if geo_requested else filt)
        if geo_requested:
            count_filt = {k: v for k, v in filt.items() if k != "coordinates"}
            count_filt["coordinates"] = {
                "$geoWithin": {
                    "$centerSphere": [[longitude, latitude], min(MAX_RADIUS_KM, max(1, radius or 25)) / 6378.1]
                }
            }
            try:
                total = db.users.count_documents(count_filt)
            except Exception:
                total = len(docs)
    except Exception:
        base_filt = {k: v for k, v in filt.items() if k != "coordinates"}
        docs = list(db.users.find(base_filt, projection))
        if geo_requested:
            from app.utils.mongo_helpers import haversine_km

            ranked = []
            max_km = min(MAX_RADIUS_KM, max(1, radius or 25))
            for doc in docs:
                coords = (doc.get("coordinates") or {}).get("coordinates") or []
                if len(coords) < 2:
                    continue
                distance = haversine_km(latitude, longitude, float(coords[1]), float(coords[0]))
                if distance <= max_km:
                    ranked.append((distance, doc))
            ranked.sort(key=lambda item: item[0])
            docs = [doc for _, doc in ranked]
        total = len(docs)
        docs = docs[skip : skip + limit]

    donors = [
        donor_public(
            doc,
            include_phone=_can_see_phone(user, doc["_id"]),
            viewer_coords=viewer_coords,
        )
        for doc in docs
    ]
    return {
        "success": True,
        "totalCount": total,
        "totalPages": (total + limit - 1) // limit,
        "currentPage": page,
        "count": len(donors),
        "data": donors,
    }


@router.get("/{donor_id}")
@limiter.limit(public_api_limit())
def get_donor(donor_id: str, request: Request, user=Depends(get_current_user)):
    if not ObjectId.is_valid(donor_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": f"Invalid id: {donor_id}"})
    restore_expired_cooldowns()
    donor = get_db().users.find_one({"_id": ObjectId(donor_id), **eligible_donor_filter()}, default_donor_projection())
    if not donor or donor.get("role") != "donor":
        raise HTTPException(status_code=404, detail={"success": False, "error": "Donor not found"})
    return {
        "success": True,
        "data": donor_public(
            donor,
            include_phone=_can_see_phone(user, donor["_id"]),
            viewer_coords=_viewer_coords(user),
        ),
    }

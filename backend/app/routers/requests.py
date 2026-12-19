from datetime import datetime, timedelta, timezone

from bson import ObjectId
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from pymongo import ReturnDocument

from app.db import get_db
from app.dependencies import get_current_user
from app.rate_limit import limiter, public_api_limit, write_api_limit
from app.schemas import CreateRequestBody, UpdateRequestBody
from app.services.blood_compat import is_compatible
from app.services.donor_eligibility import eligible_donor_filter
from app.utils.mongo_helpers import is_valid_object_id, requestor_public, serialize_doc
from app.utils.push import notify_matching_donors

router = APIRouter(prefix="/api/requests", tags=["requests"])


def _can_see_sensitive(doc: dict, viewer: dict) -> bool:
    if str(doc.get("requestor")) == str(viewer["_id"]):
        return True
    if doc.get("donor") and str(doc.get("donor")) == str(viewer["_id"]) and doc.get("status") in {"accepted", "completed"}:
        return True
    return viewer.get("role") == "admin"


def _serialize_request(doc: dict, viewer: dict) -> dict:
    serialized = serialize_doc(doc) or {}
    requestor_id = doc.get("requestor")
    if isinstance(requestor_id, ObjectId):
        user = get_db().users.find_one({"_id": requestor_id}, {"name": 1})
        serialized["requestor"] = requestor_public(user)
    if not _can_see_sensitive(doc, viewer):
        serialized.pop("contact", None)
        serialized.pop("patientName", None)
    return serialized


def _apply_cooldown(donor_id) -> None:
    get_db().users.update_one(
        {"_id": donor_id if isinstance(donor_id, ObjectId) else ObjectId(donor_id)},
        {
            "$set": {
                "lastDonationDate": datetime.now(timezone.utc),
                "nextEligibleDate": datetime.now(timezone.utc) + timedelta(days=90),
                "isAvailable": False,
            }
        },
    )


@router.get("")
@limiter.limit(public_api_limit())
def get_requests(
    request: Request,
    page: int = 1,
    limit: int = 10,
    bloodGroup: str | None = None,
    urgency: str | None = None,
    status: str | None = None,
    mine: bool = False,
    user=Depends(get_current_user),
):
    page = max(1, page)
    limit = min(50, max(1, limit))
    filt: dict = {}
    if bloodGroup:
        filt["bloodGroup"] = bloodGroup
    if urgency:
        filt["urgency"] = urgency
    if mine:
        filt["$or"] = [{"requestor": user["_id"]}, {"donor": user["_id"]}]
        if status:
            filt["status"] = status
    elif status:
        filt["status"] = status
    else:
        filt["status"] = {"$in": ["open", "accepted"]}

    if not mine and user.get("role") != "admin":
        filt["hospitalVerified"] = {"$ne": False}

    db = get_db()
    skip = (page - 1) * limit
    docs = list(db.bloodrequests.find(filt).sort("createdAt", -1).skip(skip).limit(limit))
    total = db.bloodrequests.count_documents(filt)
    data = [_serialize_request(doc, user) for doc in docs]
    return {
        "success": True,
        "totalCount": total,
        "totalPages": (total + limit - 1) // limit,
        "currentPage": page,
        "count": len(data),
        "data": data,
    }


@router.post("")
@limiter.limit(write_api_limit())
def create_request(
    request: Request,
    body: CreateRequestBody,
    background_tasks: BackgroundTasks,
    user=Depends(get_current_user),
):
    db = get_db()
    doc = {
        "patientName": body.patientName,
        "bloodGroup": body.bloodGroup,
        "hospital": body.hospital or "General Hospital",
        "location": body.location.strip(),
        "units": body.units or 1,
        "urgency": body.urgency or "Normal",
        "contact": body.contact,
        "status": "open",
        "requestor": user["_id"],
        "donorConfirmed": False,
        "createdAt": datetime.now(timezone.utc),
        "hospitalVerified": not (
            user.get("role") == "hospital" and user.get("hospitalLicense") and not user.get("hospitalVerified")
        ),
    }
    if body.latitude is not None and body.longitude is not None:
        doc["coordinates"] = {"type": "Point", "coordinates": [float(body.longitude), float(body.latitude)]}
    elif user.get("coordinates"):
        doc["coordinates"] = user["coordinates"]
    result = db.bloodrequests.insert_one(doc)
    doc["_id"] = result.inserted_id
    if doc.get("hospitalVerified", True):
        background_tasks.add_task(notify_matching_donors, doc, str(user["_id"]))
    return {"success": True, "data": serialize_doc(doc)}


@router.post("/{request_id}/accept")
@limiter.limit(write_api_limit())
def accept_request(request: Request, request_id: str, user=Depends(get_current_user)):
    if not is_valid_object_id(request_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid request ID", "code": "VALIDATION_ERROR"})
    if user.get("role") != "donor":
        raise HTTPException(status_code=403, detail={"success": False, "error": "Only donors can accept a request"})

    db = get_db()
    existing = db.bloodrequests.find_one({"_id": ObjectId(request_id)})
    if not existing:
        raise HTTPException(status_code=404, detail={"success": False, "error": "Request not found"})
    if str(existing.get("requestor")) == str(user["_id"]):
        raise HTTPException(status_code=400, detail={"success": False, "error": "You cannot accept your own request"})

    eligible = db.users.find_one({"_id": user["_id"], **eligible_donor_filter()})
    if not eligible:
        raise HTTPException(status_code=400, detail={"success": False, "error": "You are not currently eligible to donate"})
    if not is_compatible(user.get("bloodGroup"), existing.get("bloodGroup")):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Your blood group is not compatible with this request"})

    updated = db.bloodrequests.find_one_and_update(
        {"_id": existing["_id"], "status": "open", "requestor": {"$ne": user["_id"]}},
        {
            "$set": {
                "status": "accepted",
                "donor": user["_id"],
                "acceptedAt": datetime.now(timezone.utc),
                "donorConfirmed": False,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        current = db.bloodrequests.find_one({"_id": existing["_id"]})
        if not current:
            raise HTTPException(status_code=404, detail={"success": False, "error": "Request not found"})
        raise HTTPException(status_code=400, detail={"success": False, "error": "Request is not open"})
    return {"success": True, "data": _serialize_request(updated, user)}


@router.post("/{request_id}/confirm-donation")
@limiter.limit(write_api_limit())
def confirm_donation(request: Request, request_id: str, user=Depends(get_current_user)):
    if not is_valid_object_id(request_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid request ID", "code": "VALIDATION_ERROR"})
    db = get_db()
    existing = db.bloodrequests.find_one({"_id": ObjectId(request_id)})
    if not existing:
        raise HTTPException(status_code=404, detail={"success": False, "error": "Request not found"})
    if str(existing.get("donor")) != str(user["_id"]):
        raise HTTPException(status_code=403, detail={"success": False, "error": "Only the accepted donor can confirm donation"})
    if existing.get("status") != "accepted":
        raise HTTPException(status_code=400, detail={"success": False, "error": "Request is not awaiting donation confirmation"})

    db.bloodrequests.update_one({"_id": existing["_id"]}, {"$set": {"donorConfirmed": True, "donorConfirmedAt": datetime.now(timezone.utc)}})
    updated = db.bloodrequests.find_one({"_id": existing["_id"]})
    return {"success": True, "data": _serialize_request(updated, user)}


@router.put("/{request_id}")
@limiter.limit(write_api_limit())
def update_request(request: Request, request_id: str, body: UpdateRequestBody, user=Depends(get_current_user)):
    if not is_valid_object_id(request_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid request ID", "code": "VALIDATION_ERROR"})

    db = get_db()
    existing = db.bloodrequests.find_one({"_id": ObjectId(request_id)})
    if not existing:
        raise HTTPException(status_code=404, detail={"success": False, "error": "Request not found"})

    if str(existing.get("requestor")) != str(user["_id"]):
        raise HTTPException(status_code=403, detail={"success": False, "error": "Not authorized to update this request"})

    updates = body.model_dump(exclude_unset=True)
    if updates.get("status") == "completed":
        donor_id = existing.get("donor")
        if not donor_id:
            raise HTTPException(status_code=400, detail={"success": False, "error": "A donor must accept this request before it can be completed"})
        if not existing.get("donorConfirmed"):
            raise HTTPException(status_code=400, detail={"success": False, "error": "The donor must confirm the donation before completion"})
        _apply_cooldown(donor_id)
        updates["donor"] = str(donor_id)

    allowed = {"status", "units", "urgency", "hospital", "location", "contact", "patientName"}
    update_data = {k: v for k, v in updates.items() if k in allowed}
    db.bloodrequests.update_one({"_id": ObjectId(request_id)}, {"$set": update_data})
    updated = db.bloodrequests.find_one({"_id": ObjectId(request_id)})
    return {"success": True, "data": _serialize_request(updated, user)}


@router.delete("/{request_id}")
@limiter.limit(write_api_limit())
def delete_request(request: Request, request_id: str, user=Depends(get_current_user)):
    if not is_valid_object_id(request_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid request ID", "code": "VALIDATION_ERROR"})

    db = get_db()
    existing = db.bloodrequests.find_one({"_id": ObjectId(request_id)})
    if not existing:
        raise HTTPException(status_code=404, detail={"success": False, "error": "Request not found"})

    if str(existing.get("requestor")) != str(user["_id"]):
        raise HTTPException(status_code=403, detail={"success": False, "error": "Not authorized to delete this request"})

    db.bloodrequests.delete_one({"_id": ObjectId(request_id)})
    return {"success": True, "data": {}}

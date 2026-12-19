from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Request
from pymongo import ReturnDocument

from app.db import get_db
from app.dependencies import get_current_user, get_current_user_allow_unverified
from app.rate_limit import limiter, write_api_limit
from app.schemas import BlockBody, EligibilityBody, HospitalVerificationBody, ReportBody, UpdateProfileBody
from app.services.profile import apply_profile_updates
from app.utils.mongo_helpers import is_valid_object_id, user_public

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me")
def get_me(user=Depends(get_current_user_allow_unverified)):
    return {"success": True, "data": user_public(user)}


@router.put("/profile")
@limiter.limit(write_api_limit())
def update_profile(request: Request, body: UpdateProfileBody, user=Depends(get_current_user)):
    fields = body.model_dump(exclude_unset=True)
    update_data = apply_profile_updates(user, fields)
    if not update_data and "role" not in fields:
        return {"success": True, "data": user_public(user)}

    db = get_db()
    unset_data: dict[str, str] = {}
    if update_data.get("role") == "hospital":
        unset_data["bloodGroup"] = ""
    update_ops: dict = {"$set": update_data}
    if unset_data:
        update_ops["$unset"] = unset_data
    updated = db.users.find_one_and_update({"_id": user["_id"]}, update_ops, return_document=ReturnDocument.AFTER)
    if not updated:
        raise HTTPException(status_code=404, detail={"success": False, "error": "User not found"})
    return {"success": True, "data": user_public(updated)}


@router.post("/eligibility")
@limiter.limit(write_api_limit())
def submit_eligibility(request: Request, body: EligibilityBody, user=Depends(get_current_user)):
    if user.get("role") != "donor":
        raise HTTPException(status_code=403, detail={"success": False, "error": "Only donors can submit eligibility"})
    cleared = body.is_clear()
    updated = get_db().users.find_one_and_update(
        {"_id": user["_id"]},
        {
            "$set": {
                "isMedicalHistoryClear": cleared,
                "eligibilityAnswers": body.model_dump(),
                "eligibilityUpdatedAt": datetime.now(timezone.utc),
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    return {"success": True, "data": user_public(updated)}


@router.post("/hospital-verification")
@limiter.limit(write_api_limit())
def submit_hospital_verification(request: Request, body: HospitalVerificationBody, user=Depends(get_current_user)):
    if user.get("role") != "hospital":
        raise HTTPException(status_code=403, detail={"success": False, "error": "Only recipient accounts can submit verification"})
    updated = get_db().users.find_one_and_update(
        {"_id": user["_id"]},
        {
            "$set": {
                "hospitalLicense": body.hospitalLicense.strip(),
                "hospitalName": (body.hospitalName or user.get("name") or "").strip(),
                "verificationStatus": "pending",
                "hospitalVerified": False,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    return {"success": True, "data": user_public(updated)}


@router.post("/block")
@limiter.limit(write_api_limit())
def block_user(request: Request, body: BlockBody, user=Depends(get_current_user)):
    if not is_valid_object_id(body.userId):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid user ID"})
    if body.userId == str(user["_id"]):
        raise HTTPException(status_code=400, detail={"success": False, "error": "You cannot block yourself"})
    get_db().users.update_one({"_id": user["_id"]}, {"$addToSet": {"blockedUsers": ObjectId(body.userId)}})
    return {"success": True, "data": "User blocked"}


@router.post("/report")
@limiter.limit(write_api_limit())
def report_user(request: Request, body: ReportBody, user=Depends(get_current_user)):
    if not is_valid_object_id(body.userId):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid user ID"})
    get_db().reports.insert_one(
        {
            "reporterId": user["_id"],
            "reportedUserId": ObjectId(body.userId),
            "chatId": ObjectId(body.chatId) if body.chatId and is_valid_object_id(body.chatId) else None,
            "reason": body.reason.strip(),
            "createdAt": datetime.now(timezone.utc),
            "status": "open",
        }
    )
    return {"success": True, "data": "Report submitted"}


@router.delete("/me")
@limiter.limit(write_api_limit())
def delete_account(request: Request, user=Depends(get_current_user)):
    db = get_db()
    user_id = user["_id"]
    chat_ids = [chat["_id"] for chat in db.chats.find({"participants": user_id}, {"_id": 1})]
    if chat_ids:
        db.messages.delete_many({"chatId": {"$in": chat_ids}})
    db.messages.delete_many({"senderId": user_id})
    db.pushtokens.delete_many({"userId": user_id})
    db.chats.delete_many({"participants": user_id})
    db.bloodrequests.delete_many({"requestor": user_id})
    db.bloodrequests.update_many({"donor": user_id}, {"$unset": {"donor": ""}, "$set": {"status": "open", "donorConfirmed": False}})
    db.reports.delete_many({"$or": [{"reporterId": user_id}, {"reportedUserId": user_id}]})
    db.users.delete_one({"_id": user_id})
    return {"success": True, "data": "Account deleted successfully"}

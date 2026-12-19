from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo import ReturnDocument

from app.db import get_db
from app.dependencies import require_admin
from app.schemas import AdminVerifyBody
from app.utils.mongo_helpers import is_valid_object_id, serialize_doc, user_public

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/hospitals")
def list_pending_hospitals(admin=Depends(require_admin)):
    docs = list(get_db().users.find({"role": "hospital", "verificationStatus": "pending"}))
    return {"success": True, "data": [user_public(doc) | {"hospitalLicense": doc.get("hospitalLicense")} for doc in docs]}


@router.put("/hospitals/{user_id}")
def verify_hospital(user_id: str, body: AdminVerifyBody, admin=Depends(require_admin)):
    if not is_valid_object_id(user_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid user ID"})
    updated = get_db().users.find_one_and_update(
        {"_id": ObjectId(user_id), "role": "hospital"},
        {
            "$set": {
                "hospitalVerified": body.approved,
                "verificationStatus": "verified" if body.approved else "rejected",
                "verificationNote": body.note,
            }
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise HTTPException(status_code=404, detail={"success": False, "error": "Hospital account not found"})
    return {"success": True, "data": user_public(updated)}


@router.get("/reports")
def list_reports(admin=Depends(require_admin)):
    docs = list(get_db().reports.find({"status": "open"}).sort("createdAt", -1).limit(100))
    return {"success": True, "data": [serialize_doc(doc) for doc in docs]}


@router.delete("/requests/{request_id}")
def takedown_request(request_id: str, admin=Depends(require_admin)):
    if not is_valid_object_id(request_id):
        raise HTTPException(status_code=400, detail={"success": False, "error": "Invalid request ID"})
    result = get_db().bloodrequests.delete_one({"_id": ObjectId(request_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail={"success": False, "error": "Request not found"})
    return {"success": True, "data": {}}

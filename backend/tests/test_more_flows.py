from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId

from app.services.blood_compat import compatible_donor_groups, is_compatible
from app.socketio_events import create_socket_server, register_socket_events
from app.utils.mongo_helpers import coarsen_coordinates, haversine_km
from app.utils.security import generate_verification_token
from tests.helpers import auth_header, donor_doc, hospital_doc


def test_blood_compat_helpers():
    assert "O-" in compatible_donor_groups("A+")
    assert compatible_donor_groups(None) is None
    assert is_compatible("O-", "AB+")
    assert not is_compatible("A+", "O-")
    assert not is_compatible(None, "A+")


def test_coordinate_helpers():
    assert coarsen_coordinates(None) is None
    assert coarsen_coordinates({"coordinates": [77.20901, 28.61391]})["coordinates"] == [77.21, 28.61]
    assert haversine_km(28.61, 77.21, 28.61, 77.21) == 0


def test_profile_role_avatar_and_location(client, mongo_client):
    uid, doc = donor_doc("prof@test.com")
    mongo_client.users.insert_one(doc)

    bad_avatar = client.put("/api/users/profile", headers=auth_header(uid), json={"avatar": "not-an-image"})
    assert bad_avatar.status_code == 400

    switched = client.put(
        "/api/users/profile",
        headers=auth_header(uid),
        json={"role": "hospital", "latitude": 28.6, "longitude": 77.2, "notificationsEnabled": False},
    )
    assert switched.status_code == 200
    assert switched.json()["data"]["role"] == "hospital"

    missing_group = client.put("/api/users/profile", headers=auth_header(uid), json={"role": "donor"})
    assert missing_group.status_code == 400

    back = client.put(
        "/api/users/profile",
        headers=auth_header(uid),
        json={"role": "donor", "bloodGroup": "B+", "email": "prof2@test.com"},
    )
    assert back.status_code == 200
    assert back.json()["data"]["emailVerified"] is False


def test_hospital_verification_and_reports(client, mongo_client):
    hid, hospital = hospital_doc("hver@test.com", hospitalVerified=False)
    mongo_client.users.insert_one(hospital)
    submitted = client.post(
        "/api/users/hospital-verification",
        headers=auth_header(hid),
        json={"hospitalLicense": "LIC-99", "hospitalName": "City Care"},
    )
    assert submitted.status_code == 200

    donor_id, donor = donor_doc("rep@test.com")
    mongo_client.users.insert_one(donor)
    reported = client.post(
        "/api/users/report",
        headers=auth_header(donor_id),
        json={"userId": str(hid), "reason": "spam messages"},
    )
    assert reported.status_code == 200

    admin_id = ObjectId()
    mongo_client.users.insert_one(
        {"_id": admin_id, "email": "adm2@test.com", "password": "x", "name": "A", "phone": "1234567890", "location": "L", "role": "admin"}
    )
    reports = client.get("/api/admin/reports", headers=auth_header(admin_id))
    assert reports.status_code == 200
    req_id = mongo_client.bloodrequests.insert_one({"bloodGroup": "A+", "status": "open", "requestor": hid, "location": "L"}).inserted_id
    deleted = client.delete(f"/api/admin/requests/{req_id}", headers=auth_header(admin_id))
    assert deleted.status_code == 200
    forbidden = client.get("/api/admin/reports", headers=auth_header(donor_id))
    assert forbidden.status_code == 403


def test_verify_email_and_resend(client, mongo_client):
    raw, hashed, expire = generate_verification_token()
    uid, doc = donor_doc("verify@test.com", emailVerified=False, emailVerifyToken=hashed, emailVerifyExpire=expire)
    mongo_client.users.insert_one(doc)
    bad = client.post("/api/auth/verify-email", json={"token": "not-a-valid-token"})
    assert bad.status_code == 400
    ok = client.post("/api/auth/verify-email", json={"token": raw})
    assert ok.status_code == 200
    resend = client.post("/api/auth/resend-verification", headers=auth_header(uid))
    assert resend.status_code == 200


def test_register_hospital_and_reset_revokes_refresh(client, mongo_client):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "City Hospital",
            "email": "cityh@test.com",
            "password": "Password1",
            "phone": "1234567890",
            "location": "Delhi",
            "role": "hospital",
            "acceptedTerms": True,
            "hospitalLicense": "LIC-22",
            "latitude": 28.6,
            "longitude": 77.2,
        },
    )
    assert res.status_code == 201
    refresh = res.json()["refreshToken"]
    from app.utils.security import generate_reset_token

    raw, hashed, expire = generate_reset_token()
    mongo_client.users.update_one(
        {"email": "cityh@test.com"},
        {"$set": {"resetPasswordToken": hashed, "resetPasswordExpire": expire}},
    )
    reset = client.put(f"/api/auth/resetpassword/{raw}", json={"password": "Password2"})
    assert reset.status_code == 200
    reused = client.post("/api/auth/refresh", json={"refreshToken": refresh})
    assert reused.status_code == 401


def test_request_error_paths(client, mongo_client):
    owner_id, owner = hospital_doc("ownerr@test.com")
    donor_id, donor = donor_doc("donorr@test.com", "A+")
    mongo_client.users.insert_many([owner, donor])
    assert client.post("/api/requests/bad/accept", headers=auth_header(donor_id)).status_code == 400
    assert client.post(f"/api/requests/{ObjectId()}/accept", headers=auth_header(donor_id)).status_code == 404
    req_id = mongo_client.bloodrequests.insert_one(
        {"bloodGroup": "O-", "hospital": "H", "location": "L", "contact": "1234567890", "requestor": owner_id, "status": "open"}
    ).inserted_id
    incompatible = client.post(f"/api/requests/{req_id}/accept", headers=auth_header(donor_id))
    assert incompatible.status_code == 400
    complete_early = client.put(f"/api/requests/{req_id}", headers=auth_header(owner_id), json={"status": "completed"})
    assert complete_early.status_code == 400


def test_donor_detail_and_restore_availability(client, mongo_client):
    uid, doc = donor_doc(
        "cool@test.com",
        isAvailable=False,
        lastDonationDate=datetime.now(timezone.utc) - timedelta(days=100),
        nextEligibleDate=datetime.now(timezone.utc) - timedelta(days=1),
        coordinates={"type": "Point", "coordinates": [77.21, 28.61]},
    )
    mongo_client.users.insert_one(doc)
    viewer, viewer_doc = hospital_doc("viewcool@test.com")
    mongo_client.users.insert_one(viewer_doc)
    listed = client.get("/api/donors", headers=auth_header(viewer), params={"latitude": 28.61, "longitude": 77.21, "radius": 25})
    assert listed.status_code == 200
    detail = client.get(f"/api/donors/{uid}", headers=auth_header(viewer))
    assert detail.status_code == 200
    me = client.get("/api/users/me", headers=auth_header(uid))
    assert me.json()["data"]["isAvailable"] is True


def test_unverified_hospital_requests_stay_private(client, mongo_client):
    hid, hospital = hospital_doc("pendingh@test.com", hospitalVerified=False, hospitalLicense="LIC-77")
    mongo_client.users.insert_one(hospital)
    created = client.post(
        "/api/requests",
        headers=auth_header(hid),
        json={"bloodGroup": "B+", "hospital": "Pending Hospital", "location": "Ward 2", "contact": "9999999999"},
    )
    assert created.status_code == 200
    assert created.json()["data"]["hospitalVerified"] is False

    donor_id, donor = donor_doc("seeh@test.com", "B+")
    mongo_client.users.insert_one(donor)
    public_list = client.get("/api/requests", headers=auth_header(donor_id), params={"status": "open"})
    assert public_list.status_code == 200
    assert all(item["hospital"] != "Pending Hospital" for item in public_list.json()["data"])

    mine = client.get("/api/requests", headers=auth_header(hid), params={"mine": True})
    assert any(item["hospital"] == "Pending Hospital" for item in mine.json()["data"])


def test_security_headers_and_root(client):
    root = client.get("/")
    assert root.status_code == 200
    assert root.headers.get("x-content-type-options") == "nosniff"
    assert "default-src 'none'" in root.headers.get("content-security-policy", "")
    health = client.get("/health")
    assert health.status_code == 200


@pytest.mark.asyncio
async def test_socket_connect_and_join(mongo_client):
    sio = create_socket_server()
    register_socket_events(sio)
    handlers = sio.handlers["/"]
    assert await handlers["connect"]("sid1", {}, None) is False
    assert await handlers["connect"]("sid1", {}, {"token": "bad"}) is False
    await handlers["join_chat"]("sid1", "bad")

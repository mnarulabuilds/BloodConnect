import base64
from datetime import datetime, timezone

from app.config import get_settings
from tests.helpers import auth_header, donor_doc, hospital_doc

MINIMAL_JPEG = "data:image/jpeg;base64," + base64.b64encode(b"\xff\xd8\xff\xdb\x00").decode()
SVG_DATA_URL = "data:image/svg+xml;base64," + base64.b64encode(b"<svg xmlns='http://www.w3.org/2000/svg'></svg>").decode()
SCRIPT_DATA_URL = "data:image/png;base64," + base64.b64encode(b"<script>alert(1)</script>").decode()


def _enable_email_verification(monkeypatch):
    monkeypatch.setenv("REQUIRE_EMAIL_VERIFICATION", "true")
    get_settings.cache_clear()


def test_unverified_user_cannot_login_or_use_protected_routes(client, mongo_client, monkeypatch):
    _enable_email_verification(monkeypatch)
    uid, doc = donor_doc("unverified@test.com", emailVerified=False)
    mongo_client.users.insert_one(doc)

    login = client.post("/api/auth/login", json={"email": "unverified@test.com", "password": "Password1"})
    assert login.status_code == 403
    assert login.json()["code"] == "EMAIL_NOT_VERIFIED"

    denied = client.get("/api/donors", headers=auth_header(uid))
    assert denied.status_code == 403
    assert denied.json()["code"] == "EMAIL_NOT_VERIFIED"

    me = client.get("/api/users/me", headers=auth_header(uid))
    assert me.status_code == 200
    assert me.json()["data"]["emailVerified"] is False

    resend = client.post("/api/auth/resend-verification", headers=auth_header(uid))
    assert resend.status_code == 200


def test_verified_user_can_login_when_verification_required(client, mongo_client, monkeypatch):
    _enable_email_verification(monkeypatch)
    _uid, doc = donor_doc("verified@test.com", emailVerified=True)
    mongo_client.users.insert_one(doc)

    login = client.post("/api/auth/login", json={"email": "verified@test.com", "password": "Password1"})
    assert login.status_code == 200
    me = client.get("/api/users/me", headers={"Authorization": f"Bearer {login.json()['accessToken']}"})
    assert me.status_code == 200


def test_avatar_rejects_svg_and_script_payloads(client, mongo_client):
    uid, doc = donor_doc("avatar@test.com")
    mongo_client.users.insert_one(doc)

    svg = client.put("/api/users/profile", headers=auth_header(uid), json={"avatar": SVG_DATA_URL})
    assert svg.status_code == 400

    script = client.put("/api/users/profile", headers=auth_header(uid), json={"avatar": SCRIPT_DATA_URL})
    assert script.status_code == 400

    html = client.put(
        "/api/users/profile",
        headers=auth_header(uid),
        json={"avatar": "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg=="},
    )
    assert html.status_code == 400

    ok = client.put("/api/users/profile", headers=auth_header(uid), json={"avatar": MINIMAL_JPEG})
    assert ok.status_code == 200
    assert ok.json()["data"]["avatar"] == MINIMAL_JPEG


def test_accept_request_is_conditional_on_open_status(client, mongo_client):
    owner_id, owner = hospital_doc("race-owner@test.com")
    first_id, first = donor_doc("race-one@test.com", "O-")
    second_id, second = donor_doc("race-two@test.com", "O-")
    mongo_client.users.insert_many([owner, first, second])
    req_id = mongo_client.bloodrequests.insert_one(
        {
            "bloodGroup": "A+",
            "hospital": "H",
            "location": "L",
            "contact": "1234567890",
            "requestor": owner_id,
            "status": "open",
            "donorConfirmed": False,
            "createdAt": datetime.now(timezone.utc),
        }
    ).inserted_id

    first_accept = client.post(f"/api/requests/{req_id}/accept", headers=auth_header(first_id))
    assert first_accept.status_code == 200
    assert first_accept.json()["data"]["status"] == "accepted"

    second_accept = client.post(f"/api/requests/{req_id}/accept", headers=auth_header(second_id))
    assert second_accept.status_code == 400
    stored = mongo_client.bloodrequests.find_one({"_id": req_id})
    assert stored["status"] == "accepted"
    assert stored["donor"] == first_id


def test_csp_header_present(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "default-src 'none'" in response.headers.get("content-security-policy", "")
    assert response.headers.get("x-frame-options") == "DENY"

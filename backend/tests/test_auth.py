

from app.utils.security import create_access_token, create_refresh_token
from tests.helpers import donor_doc


def _create_donor(db, email="donor@test.com"):
    uid, doc = donor_doc(email)
    db.users.insert_one(doc)
    return uid


def test_register_requires_blood_group(client):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "a@test.com",
            "password": "Password1",
            "phone": "1234567890",
            "location": "X",
            "acceptedTerms": True,
        },
    )
    assert res.status_code == 400


def test_register_and_login(client, mongo_client):
    res = client.post(
        "/api/auth/register",
        json={
            "name": "Alice",
            "email": "alice@test.com",
            "password": "Password1",
            "phone": "1234567890",
            "location": "Delhi",
            "bloodGroup": "A+",
            "acceptedTerms": True,
        },
    )
    assert res.status_code == 201
    assert res.json()["accessToken"]
    assert res.json()["user"]["isMedicalHistoryClear"] is False

    bad = client.post("/api/auth/login", json={"email": "alice@test.com", "password": "wrong"})
    assert bad.status_code == 401

    ok = client.post("/api/auth/login", json={"email": "alice@test.com", "password": "Password1"})
    assert ok.status_code == 200
    assert ok.json()["user"]["email"] == "alice@test.com"


def test_refresh_and_logout(client, mongo_client):
    _create_donor(mongo_client, "refresh@test.com")
    login = client.post("/api/auth/login", json={"email": "refresh@test.com", "password": "Password1"})
    tokens = login.json()
    refreshed = client.post("/api/auth/refresh", json={"refreshToken": tokens["refreshToken"]})
    assert refreshed.status_code == 200

    logout = client.post(
        "/api/auth/logout",
        headers={"Authorization": f"Bearer {refreshed.json()['accessToken']}"},
    )
    assert logout.status_code == 200


def test_refresh_token_cannot_call_api(client, mongo_client):
    uid = _create_donor(mongo_client, "refreshapi@test.com")
    refresh = create_refresh_token(uid)
    res = client.get("/api/users/me", headers={"Authorization": f"Bearer {refresh}"})
    assert res.status_code == 401


def test_access_token_cannot_refresh(client, mongo_client):
    uid = _create_donor(mongo_client, "accessrefresh@test.com")
    res = client.post("/api/auth/refresh", json={"refreshToken": create_access_token(uid)})
    assert res.status_code == 401


def test_forgot_password_unknown_user(client):
    res = client.post("/api/auth/forgotpassword", json={"email": "missing@test.com"})
    assert res.status_code == 200
    assert res.json()["success"] is True


def test_validation_errors(client):
    res = client.post("/api/auth/register", json={})
    assert res.status_code == 400
    assert res.json()["code"] == "VALIDATION_ERROR"

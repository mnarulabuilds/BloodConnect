from datetime import datetime, timezone

from tests.helpers import auth_header, donor_doc, hospital_doc


def test_donor_listing_requires_auth_and_hides_pii(client, mongo_client):
    uid, doc = donor_doc("d1@test.com", "O+")
    mongo_client.users.insert_one(doc)
    viewer, viewer_doc = hospital_doc("viewer@test.com")
    mongo_client.users.insert_one(viewer_doc)

    unauth = client.get("/api/donors")
    assert unauth.status_code == 401

    donors = client.get("/api/donors", headers=auth_header(viewer))
    assert donors.status_code == 200
    payload = donors.json()
    assert payload["totalCount"] >= 1
    first = payload["data"][0]
    assert "password" not in first
    assert "phone" not in first
    assert "isMedicalHistoryClear" not in first
    assert first["name"].startswith("Donor")

    stats = client.get("/api/donors/stats", headers=auth_header(viewer))
    assert stats.status_code == 200
    assert stats.json()["totalDonors"] >= 1
    assert "urgentCount" in stats.json()


def test_requests_crud_and_privacy(client, mongo_client):
    user_id, hospital = hospital_doc("req@test.com")
    mongo_client.users.insert_one(hospital)
    created = client.post(
        "/api/requests",
        headers=auth_header(user_id),
        json={
            "bloodGroup": "A+",
            "hospital": "City Hospital",
            "location": "Block A",
            "contact": "9999999999",
            "urgency": "Urgent",
            "patientName": "Pat",
        },
    )
    assert created.status_code == 200
    request_id = created.json()["data"]["_id"]

    listed = client.get("/api/requests", headers=auth_header(user_id))
    assert listed.status_code == 200
    assert listed.json()["count"] >= 1
    assert listed.json()["data"][0]["contact"] == "9999999999"

    other_id, other = donor_doc("other@test.com", "A+")
    mongo_client.users.insert_one(other)
    public_view = client.get("/api/requests", headers=auth_header(other_id))
    assert "contact" not in public_view.json()["data"][0]
    assert "patientName" not in public_view.json()["data"][0]

    updated = client.put(
        f"/api/requests/{request_id}",
        headers=auth_header(user_id),
        json={"status": "cancelled"},
    )
    assert updated.status_code == 200

    deleted = client.delete(f"/api/requests/{request_id}", headers=auth_header(user_id))
    assert deleted.status_code == 200


def test_accept_confirm_and_complete(client, mongo_client):
    owner_id, owner = hospital_doc("owner2@test.com")
    donor_id, donor = donor_doc("donor2@test.com", "O-")
    mongo_client.users.insert_many([owner, donor])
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

    accepted = client.post(f"/api/requests/{req_id}/accept", headers=auth_header(donor_id))
    assert accepted.status_code == 200
    assert accepted.json()["data"]["status"] == "accepted"

    confirmed = client.post(f"/api/requests/{req_id}/confirm-donation", headers=auth_header(donor_id))
    assert confirmed.status_code == 200

    completed = client.put(
        f"/api/requests/{req_id}",
        headers=auth_header(owner_id),
        json={"status": "completed"},
    )
    assert completed.status_code == 200
    donor_after = mongo_client.users.find_one({"_id": donor_id})
    assert donor_after["isAvailable"] is False
    assert donor_after["nextEligibleDate"] is not None

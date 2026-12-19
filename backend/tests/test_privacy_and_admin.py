from bson import ObjectId

from tests.helpers import auth_header, donor_doc, hospital_doc


def test_eligibility_and_profile_cannot_set_medical_flag(client, mongo_client):
    uid, doc = donor_doc("elig@test.com")
    doc["isMedicalHistoryClear"] = False
    mongo_client.users.insert_one(doc)

    ignored = client.put("/api/users/profile", headers=auth_header(uid), json={"isMedicalHistoryClear": True})
    assert ignored.status_code == 200
    assert mongo_client.users.find_one({"_id": uid})["isMedicalHistoryClear"] is False

    cleared = client.post(
        "/api/users/eligibility",
        headers=auth_header(uid),
        json={
            "ageAtLeast18": True,
            "weightAtLeast50kg": True,
            "feelingWell": True,
            "notPregnant": True,
            "noRecentIllness": True,
            "noRecentTattooOrTravelRisk": True,
        },
    )
    assert cleared.status_code == 200
    assert cleared.json()["data"]["isMedicalHistoryClear"] is True


def test_admin_hospital_verification(client, mongo_client):
    admin_id = ObjectId()
    mongo_client.users.insert_one({"_id": admin_id, "email": "admin@test.com", "password": "x", "name": "A", "phone": "1234567890", "location": "L", "role": "admin"})
    hid, hospital = hospital_doc("pending@test.com", hospitalVerified=False, verificationStatus="pending", hospitalLicense="LIC-1")
    mongo_client.users.insert_one(hospital)

    listed = client.get("/api/admin/hospitals", headers=auth_header(admin_id))
    assert listed.status_code == 200
    verified = client.put(f"/api/admin/hospitals/{hid}", headers=auth_header(admin_id), json={"approved": True})
    assert verified.status_code == 200
    assert verified.json()["data"]["hospitalVerified"] is True


def test_block_prevents_chat(client, mongo_client):
    uid1, doc1 = donor_doc("b1@test.com")
    uid2, doc2 = donor_doc("b2@test.com")
    mongo_client.users.insert_many([doc1, doc2])
    blocked = client.post("/api/users/block", headers=auth_header(uid1), json={"userId": str(uid2)})
    assert blocked.status_code == 200
    start = client.post("/api/chats", headers=auth_header(uid1), json={"recipientId": str(uid2)})
    assert start.status_code == 403

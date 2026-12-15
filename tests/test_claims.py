"""Claims (FR-06, FR-07) and private verification details (FR-09)."""
from tests.conftest import assert_error, client, find_item

CLAIM = {"message": "These are mine, I left them on the second floor.", "verificationAnswer": "Scratch on the left cup"}


def claim_headphones(headers, body=CLAIM):
    item = find_item(headers, "Black over-ear headphones")
    return item, client.post(f"/api/v1/items/{item['id']}/claims", headers=headers, json=body)


def test_submit_claim(leyla):
    _, r = claim_headphones(leyla)
    assert r.status_code == 201
    data = r.json()["data"]
    assert data["status"] == "pending" and data["contact"] is None and "secretDetail" not in data


def test_answer_required_when_item_has_secret(leyla):
    _, r = claim_headphones(leyla, {"message": "These are mine, I promise you."})
    err = assert_error(r, 400, "VALIDATION_ERROR")
    assert err["details"][0]["field"] == "verificationAnswer"


def test_cannot_claim_own_lost_or_twice(leyla, murad):
    _, r = claim_headphones(murad)
    assert_error(r, 409, "CONFLICT")
    lost = find_item(murad, "Black Sony headphones")
    assert_error(client.post(f"/api/v1/items/{lost['id']}/claims", headers=murad, json=CLAIM), 409, "CONFLICT")
    claim_headphones(leyla)
    _, r = claim_headphones(leyla)
    assert_error(r, 409, "CONFLICT")


def test_finder_sees_answer_next_to_secret(leyla, murad):
    claim_headphones(leyla)
    claims = client.get("/api/v1/claims", headers=murad, params={"role": "received"}).json()["data"]
    mine = next(c for c in claims if c["item"]["title"] == "Black over-ear headphones")
    assert mine["verificationAnswer"] == "Scratch on the left cup"
    assert mine["secretDetail"] == "Small scratch on the left ear cup"


def test_other_students_cannot_see_claims(leyla, nigar):
    item, _ = claim_headphones(leyla)
    assert client.get(f"/api/v1/items/{item['id']}/claims", headers=nigar).json()["data"] == []


def test_approve_resolves_item_and_rejects_others(leyla, murad, nigar):
    item, r = claim_headphones(leyla)
    leyla_claim = r.json()["data"]["id"]
    nigar_claim = client.post(f"/api/v1/items/{item['id']}/claims", headers=nigar,
                              json={"message": "I think these are mine actually.", "verificationAnswer": "No marks"}).json()["data"]["id"]

    assert_error(client.patch(f"/api/v1/claims/{leyla_claim}", headers=leyla, json={"status": "approved"}), 403, "FORBIDDEN")
    r = client.patch(f"/api/v1/claims/{leyla_claim}", headers=murad, json={"status": "approved"})
    assert r.status_code == 200
    assert r.json()["data"]["contact"] == {"name": "Leyla Hasanova", "email": "leyla@campusfind.test"}

    detail = client.get(f"/api/v1/items/{item['id']}", headers=leyla).json()["data"]
    assert detail["status"] == "resolved" and detail["myClaim"]["status"] == "approved"
    sent = client.get("/api/v1/claims", headers=leyla).json()["data"]
    assert sent[0]["contact"]["email"] == "murad@campusfind.test"
    other = client.get("/api/v1/claims", headers=nigar).json()["data"][0]
    assert other["id"] == nigar_claim and other["status"] == "rejected" and other["contact"] is None
    assert_error(client.patch(f"/api/v1/claims/{leyla_claim}", headers=murad, json={"status": "rejected"}), 409, "CONFLICT")


def test_reject_and_withdraw(leyla, murad, nigar):
    _, r = claim_headphones(leyla)
    claim_id = r.json()["data"]["id"]
    assert_error(client.patch(f"/api/v1/claims/{claim_id}", headers=nigar, json={"status": "rejected"}), 404, "NOT_FOUND")
    assert_error(client.patch(f"/api/v1/claims/{claim_id}", headers=murad, json={"status": "withdrawn"}), 403, "FORBIDDEN")
    assert client.patch(f"/api/v1/claims/{claim_id}", headers=leyla, json={"status": "withdrawn"}).json()["data"]["status"] == "withdrawn"
    _, r = claim_headphones(leyla)
    claim_id = r.json()["data"]["id"]
    assert client.patch(f"/api/v1/claims/{claim_id}", headers=murad, json={"status": "rejected"}).json()["data"]["status"] == "rejected"


def test_claim_limit(leyla, murad):
    for _ in range(3):
        _, r = claim_headphones(leyla)
        client.patch(f"/api/v1/claims/{r.json()['data']['id']}", headers=murad, json={"status": "rejected"})
    _, r = claim_headphones(leyla)
    assert_error(r, 409, "CONFLICT")


def test_decision_validation(leyla, murad):
    _, r = claim_headphones(leyla)
    err = assert_error(client.patch(f"/api/v1/claims/{r.json()['data']['id']}", headers=murad, json={"status": "maybe"}),
                       400, "VALIDATION_ERROR")
    assert err["details"][0]["field"] == "status"


def test_seeded_incoming_claim(nigar):
    claims = client.get("/api/v1/claims", headers=nigar, params={"role": "received"}).json()["data"]
    assert len(claims) == 1 and claims[0]["claimant"]["name"] == "Murad Karimov"

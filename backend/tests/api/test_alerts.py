from fastapi.testclient import TestClient


def test_alerts_in_either_language(client: TestClient) -> None:
    english = client.get("/api/alerts").json()
    hindi = client.get("/api/alerts", params={"lang": "hi"}).json()

    # Days 1 and 2 are in the learning phase: one basic alarm per machine and day.
    basic = [a for a in english if a["alert_type"] == "basic_alarm_info"]
    assert len(basic) == 2
    assert all(a["recipient_role"] == "supervisor" and a["sent_language"] == "en" for a in basic)
    assert "compressor" in basic[0]["body"]
    assert basic[0]["reply_kind"] == "none"
    same_in_hindi = next(a for a in hindi if a["id"] == basic[0]["id"])
    assert same_in_hindi["language"] == "hi"
    assert "कंप्रेसर" in same_in_hindi["body"]


def test_reply_rules(client: TestClient) -> None:
    alert_id = client.get("/api/alerts").json()[0]["id"]

    in_story = client.post(f"/api/alerts/{alert_id}/reply", json={"code": "1"})
    client.post("/api/sim/mode", json={"mode": "live"})
    to_information = client.post(f"/api/alerts/{alert_id}/reply", json={"code": "1"})
    unknown = client.post("/api/alerts/999999/reply", json={"code": "1"})

    assert in_story.status_code == 409
    assert to_information.status_code == 422
    assert "information" in to_information.json()["message"]
    assert unknown.status_code == 404

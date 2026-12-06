import base64

from app.config import settings


def test_hosted_api_protects_reads_and_modifications(client, monkeypatch):
    monkeypatch.setattr(settings, "hosted_mode", True)
    monkeypatch.setattr(settings, "pulse_auth_username", "pulse")
    monkeypatch.setattr(settings, "pulse_auth_password", "test-long-password-only-for-tests")
    monkeypatch.setattr(settings, "pulse_allowed_hosts", "pulse.example")
    headers = {"host": "pulse.example"}
    assert client.get("/api/state", headers=headers).status_code == 401
    assert client.get("/api/session", headers=headers).status_code == 401
    authorization = "Basic " + base64.b64encode(b"pulse:test-long-password-only-for-tests").decode()
    headers["authorization"] = authorization
    assert client.get("/api/state", headers=headers).status_code == 200
    assert client.get("/api/state", headers={**headers, "host": "attacker.example"}).status_code == 403
    token = client.get("/api/session", headers=headers).json()["data"]["token"]
    r = client.post("/api/goals", headers={**headers, "origin": "https://attacker.example", "x-pulse-token": token}, json={})
    assert r.status_code == 403


def test_hosted_missing_auth_fails_closed(client, monkeypatch):
    monkeypatch.setattr(settings, "hosted_mode", True)
    monkeypatch.setattr(settings, "pulse_auth_username", "")
    monkeypatch.setattr(settings, "pulse_auth_password", "")
    assert client.get("/api/health").status_code == 401

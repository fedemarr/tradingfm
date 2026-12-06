from app.db import now


def test_demo_personal_separation_and_csrf(client, post):
    demo = client.get("/api/state?workspace=demo").json()["data"]
    personal = client.get("/api/state?workspace=personal").json()["data"]
    assert len(demo["movements"]) > 0 and personal["movements"] == []
    assert personal["budget"]["spent_usd"] == "0"
    assert client.post("/api/goals", json={}).status_code == 403
    assert client.get("/api/state?workspace=other").status_code == 422
    assert post("ai", {"module": "trading"}, "demo").status_code == 422
    assert post("market/refresh", {}, "personal").status_code == 422
    assert post("ai", {"module": "planning"}).status_code == 422


def test_create_correction_export_import(client, post):
    m = {"type": "income", "account": "Banco", "amount": "123.45", "currency": "ARS", "at": now().isoformat()}
    response = post("movements", m)
    assert response.status_code == 200
    rid = response.json()["data"]["id"]
    exported = client.get("/api/export/movements?workspace=personal").text
    preview = post("import/preview", {"content": exported}).json()["data"]
    assert preview["errors"] and preview["rows"] == []
    assert post(f"correct/{rid}", {"reason": "Monto mal cargado"}).status_code == 200
    assert client.get("/api/state?workspace=personal").json()["data"]["movements"] == []
    assert post(f"correct/{rid}", {"reason": "Repetido"}).status_code == 422
    assert post("import/commit", {"content": exported}).status_code == 200
    assert post("import/commit", {"content": exported}).status_code == 422
    assert "123.45" in client.get("/api/export/movements?workspace=personal").text


def test_instrument_identity_and_manual_quote(client, post):
    i = {"name": "Ejemplo", "ticker": "ABC", "market": "BYMA", "currency": "ARS", "type": "cedear"}
    a = post("instruments", i).json()["data"]["id"]
    assert post("instruments", i).status_code == 409
    assert post("instruments", {**i, "market": "NYSE", "currency": "USD", "type": "stock"}).status_code == 200
    assert post("prices", {"instrument": a, "value": "100", "currency": "USD", "source": "Manual", "at": now().isoformat()}).status_code == 422
    assert post("prices", {"instrument": a, "value": "100", "currency": "ARS", "source": "Manual", "at": now().isoformat()}).status_code == 200
    assert post("instruments", {**i, "type": "bond"}).status_code == 422


def test_no_oversell_or_cross_workspace_correction(client, post):
    t = {
        "mode": "manual",
        "symbol": "BTCUSDT",
        "side": "buy",
        "quantity": "1",
        "price": "100",
        "stop": "90",
        "target": "120",
        "at": now().isoformat(),
    }
    r = post("trades", t).json()["data"]
    assert post("trades", {**t, "side": "sell", "quantity": "2"}).status_code == 422
    assert post("correct/" + r["id"], {"reason": "Intento cruzado"}, "demo").status_code == 422
    assert post("trades", {**t, "side": "sell", "quantity": ".5"}).status_code == 200
    assert post("correct/" + r["id"], {"reason": "No debe permitir saldo corto"}).status_code == 422

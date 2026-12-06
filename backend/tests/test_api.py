import io

from tests.conftest import PW, make_client


def test_auth_rules(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/register", json={"email": "w@example.com", "password": "short1"}).status_code == 422
    assert client.post("/api/v1/auth/register", json={"email": "w@example.com", "password": "onlyletterspass"}).status_code == 422
    c = make_client("carol@example.com")
    assert c.get("/api/v1/auth/me").json()["email"] == "carol@example.com"
    assert make_client.__call__ and c.post("/api/v1/auth/register", json={"email": "CAROL@example.com", "password": PW}).status_code == 409
    bad = client.post("/api/v1/auth/login", json={"email": "carol@example.com", "password": "wrong-pass-1"})
    unk = client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong-pass-1"})
    assert bad.status_code == unk.status_code == 401 and bad.json() == unk.json()
    ck = c.post("/api/v1/auth/login", json={"email": "carol@example.com", "password": PW}).headers["set-cookie"].lower()
    assert "httponly" in ck and "samesite=lax" in ck


def test_logout_revokes_session():
    c = make_client("dave@example.com")
    token = c.cookies.get("ql_session")
    assert c.post("/api/v1/auth/logout").status_code == 204
    c.cookies.set("ql_session", token)  # replay the old token
    assert c.get("/api/v1/auth/me").status_code == 401


def test_password_hash_not_exposed_or_plain(alice):
    assert "password" not in alice.get("/api/v1/auth/me").text


def test_user_isolation(alice, bob):
    i = alice.get("/api/v1/instruments").json()[0]["id"]
    b = alice.post("/api/v1/backtests", json={"strategy_type": "momentum", "parameters": {"lookback": 60}, "instrument_id": i}).json()["id"]
    s = alice.post("/api/v1/strategies", json={"name": "mine", "type": "momentum"}).json()["id"]
    r = alice.post("/api/v1/reports", json={"title": "x", "backtest_ids": [b]}).json()["id"]
    for path in (f"/api/v1/backtests/{b}", f"/api/v1/backtests/{b}/trades", f"/api/v1/risk/backtests/{b}", f"/api/v1/strategies/{s}", f"/api/v1/reports/{r}",
                 f"/api/v1/reports/{r}/export.pdf"):
        assert bob.get(path).status_code == 404, path
    assert bob.delete(f"/api/v1/backtests/{b}").status_code == 404
    assert bob.post("/api/v1/reports", json={"title": "steal", "backtest_ids": [b]}).status_code == 404
    assert b not in [x["id"] for x in bob.get("/api/v1/backtests").json()]


def test_unauthenticated_everywhere(client):
    from fastapi.testclient import TestClient

    from app.main import app
    anon = TestClient(app)
    for p in ("/api/v1/instruments", "/api/v1/backtests", "/api/v1/portfolio", "/api/v1/reports", "/api/v1/dashboard", "/api/v1/strategies"):
        assert anon.get(p).status_code == 401, p
    assert anon.get("/api/health").status_code == 200


def test_upload_validation_and_isolation(alice, bob):
    rows = ["date,open,high,low,close,volume"] + [f"2024-{1 + i // 28:02d}-{1 + i % 28:02d},100,105,95,{100 + i * 0.1},1000" for i in range(60)]
    good = "\n".join(rows).encode()
    r = alice.post("/api/v1/market-data/upload", files={"file": ("x.csv", io.BytesIO(good), "text/csv")}, data={"symbol": "mine"})
    assert r.status_code == 201, r.text
    assert r.json()["instrument"]["data_source"]["freshness"] == "historical" and r.json()["instrument"]["symbol"] == "MINE"
    assert "MINE" not in [i["symbol"] for i in bob.get("/api/v1/instruments").json()]
    assert alice.post("/api/v1/market-data/upload", files={"file": ("x.txt", io.BytesIO(good), "text/plain")}, data={"symbol": "A"}).status_code == 422
    assert alice.post("/api/v1/market-data/upload", files={"file": ("x.csv", io.BytesIO(b""), "text/csv")}, data={"symbol": "A"}).status_code == 422
    assert alice.post("/api/v1/market-data/upload", files={"file": ("x.csv", io.BytesIO(b"a,b\n1,2\n"), "text/csv")}, data={"symbol": "A"}).status_code == 422
    assert alice.post("/api/v1/market-data/upload", files={"file": ("x.csv", io.BytesIO(good), "text/csv")}, data={"symbol": "bad sym;drop"}).status_code == 422


def test_sample_data_labelled_demo(alice):
    for i in alice.get("/api/v1/instruments").json():
        if i["is_global"]:
            assert i["data_source"]["freshness"] == "demo"


def test_validation_errors_are_uniform(alice):
    r = alice.post("/api/v1/backtests", json={"instrument_id": 1})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"
    assert alice.post("/api/v1/backtests", json={"strategy_type": "sma_crossover", "instrument_id": 1, "optimise": True, "validation_mode": "full"}).status_code == 422
    assert alice.post("/api/v1/backtests", json={"strategy_type": "sma_crossover", "instrument_id": 999999}).status_code == 404
    assert alice.get("/api/v1/instruments/1/prices?start=2025-01-01&end=2024-01-01").status_code == 422
    assert "Traceback" not in alice.get("/api/v1/backtests/99999").text


def test_backtest_modes_and_reproducible(alice):
    i = alice.get("/api/v1/instruments").json()[0]["id"]
    body = {"strategy_type": "sma_crossover", "parameters": {"short_window": 10, "long_window": 40}, "instrument_id": i}
    a = alice.post("/api/v1/backtests", json=body).json()
    b = alice.post("/api/v1/backtests", json=body).json()
    assert a["metrics"]["full"]["total_return"] == b["metrics"]["full"]["total_return"] and a["data_fingerprint"] == b["data_fingerprint"]
    assert "out_of_sample" in a["metrics"] and a["split_date"]
    o = alice.post("/api/v1/backtests", json={**body, "optimise": True}).json()
    assert o["config_snapshot"]["param_selection"] == "train_only_grid_search" and o["config_snapshot"]["oos_clean"] is True
    w = alice.post("/api/v1/backtests", json={**body, "validation_mode": "walk_forward", "optimise": True}).json()
    assert "walk_forward" in w["metrics"] and w["config_snapshot"]["walk_forward_windows"]
    full = alice.post("/api/v1/backtests", json={**body, "validation_mode": "full"}).json()
    assert "out_of_sample" not in full["metrics"]
    assert all(v == [] for v in [a["config_snapshot"]["causality_violations"]])
    risk = alice.get(f"/api/v1/risk/backtests/{a['id']}").json()
    assert abs(risk["strategy"]["total_return"] - a["metrics"]["full"]["total_return"]) < 1e-6  # persisted curve is consistent


def test_portfolio_accounting_rules(bob):
    i = bob.get("/api/v1/instruments").json()[0]["id"]
    pf = bob.get("/api/v1/portfolio").json()
    assert pf["cash"] == 1_000_000
    r = bob.post("/api/v1/portfolio/transactions", json={"instrument_id": i, "side": "sell", "quantity": 1})
    assert r.status_code == 422  # no short selling
    assert bob.post("/api/v1/portfolio/transactions", json={"instrument_id": i, "side": "buy", "quantity": 1e8}).status_code == 422  # no leverage
    assert bob.post("/api/v1/portfolio/transactions", json={"instrument_id": i, "side": "buy", "quantity": 10, "price": 1e9}).status_code == 422  # outside day range
    assert bob.post("/api/v1/portfolio/transactions", json={"instrument_id": i, "side": "buy", "quantity": -5}).status_code == 422
    t = bob.post("/api/v1/portfolio/transactions", json={"instrument_id": i, "side": "buy", "quantity": 10, "fees": 5}).json()
    p = bob.get("/api/v1/portfolio").json()
    assert abs(p["cash"] - (1_000_000 - 10 * t["price"] - 5)) < 1e-6
    assert abs(p["total_value"] - (p["cash"] + p["market_value"])) < 1e-6
    h = p["holdings"][0]
    assert abs(h["avg_cost"] - (10 * t["price"] + 5) / 10) < 1e-9
    s = bob.post("/api/v1/portfolio/transactions", json={"instrument_id": i, "side": "sell", "quantity": 4}).json()
    assert abs(s["realised_pnl"] - 4 * (s["price"] - h["avg_cost"])) < 1e-6
    p2 = bob.get("/api/v1/portfolio").json()
    assert p2["holdings"][0]["quantity"] == 6
    assert abs(p2["total_value"] - (p2["cash"] + p2["market_value"])) < 1e-6


def test_report_exports(alice):
    i = alice.get("/api/v1/instruments").json()[0]["id"]
    b = alice.post("/api/v1/backtests", json={"strategy_type": "momentum", "parameters": {"lookback": 60}, "instrument_id": i}).json()["id"]
    r = alice.post("/api/v1/reports", json={"title": "T", "hypothesis": "H", "backtest_ids": [b, b]}).json()
    assert len(r["backtests"]) == 1  # duplicates collapsed
    csv_ = alice.get(f"/api/v1/reports/{r['id']}/export.csv")
    assert "not actual trading performance" in csv_.text and "sharpe" in csv_.text
    assert alice.delete(f"/api/v1/reports/{r['id']}").status_code == 204
    assert alice.get(f"/api/v1/reports/{r['id']}").status_code == 404


def test_forgot_and_reset_password(client, caplog):
    import re
    from tests.conftest import make_client
    c = make_client("forgot@example.com")
    with caplog.at_level("WARNING", logger="quantlab.email"):
        a = client.post("/api/v1/auth/forgot-password", json={"email": "forgot@example.com"})
        b = client.post("/api/v1/auth/forgot-password", json={"email": "ghost@example.com"})
    assert a.status_code == b.status_code == 200 and a.json() == b.json()  # no account enumeration
    links = re.findall(r"token=(\S+)", caplog.text)
    assert len(links) == 1  # only the real account got a link
    token = links[0]
    assert client.post("/api/v1/auth/reset-password", json={"token": "garbage-token-value", "new_password": "New-passw0rd-ok"}).status_code == 400
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "weak"}).status_code == 422
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "New-passw0rd-ok"}).status_code == 200
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "Other-passw0rd-1"}).status_code == 400  # single use
    assert c.get("/api/v1/auth/me").status_code == 401  # old sessions revoked
    assert client.post("/api/v1/auth/login", json={"email": "forgot@example.com", "password": "New-passw0rd-ok"}).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": "forgot@example.com", "password": "correct-horse-9"}).status_code == 401

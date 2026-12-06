import json

import pytest

pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

import webapp.server as server  # noqa: E402
from database.database import Database  # noqa: E402

BASE = {"dataset": "SYNTHETIC", "synthetic_seed": 11, "synthetic_days": 900, "strategy": "ma_crossover"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "_db", Database(tmp_path / "api.db"))
    server._uploads.clear()
    return TestClient(server.app)


def test_frontend_is_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "QUANTLAB" in r.text
    assert client.get("/app.js").status_code == 200 and client.get("/charts.js").status_code == 200


def test_datasets_and_strategies(client):
    names = [d["name"] for d in client.get("/api/datasets").json()["datasets"]]
    assert "SYNTHETIC" in names
    s = client.get("/api/strategies").json()
    assert set(s["strategies"]) == {"ma_crossover", "momentum", "mean_reversion"}
    assert "sharpe" in s["selection_metrics"]


def test_data_endpoint_and_quality(client):
    d = client.get("/api/data", params={"dataset": "SYNTHETIC", "seed": 3, "days": 400}).json()
    assert d["n_bars"] == 400 and len(d["close"]) == 400 and d["quality"]["is_clean"]
    r = client.get("/api/data", params={"dataset": "SYNTHETIC", "days": 400, "start": "2030-01-01"})
    assert r.status_code == 422  # empty range -> clear error, not a crash


def test_dirty_file_reports_issues_when_present(client):
    names = [d["name"] for d in client.get("/api/datasets").json()["datasets"]]
    dirty = [n for n in names if "dirty" in n.lower()]
    if not dirty:
        pytest.skip("sample data not generated")
    d = client.get("/api/data", params={"dataset": dirty[0]}).json()
    assert not d["quality"]["is_clean"] and d["quality"]["issues"]
    assert any(row["close"] is None for row in d["raw_preview"]) or d["quality"]["duplicate_dates"] > 0


def test_unknown_dataset_and_path_traversal_rejected(client):
    assert client.get("/api/data", params={"dataset": "nope.csv"}).status_code == 404
    assert client.get("/api/data", params={"dataset": "../../etc/passwd"}).status_code == 404
    assert client.get("/api/data", params={"dataset": "..\\..\\README.md"}).status_code == 404


def test_analytics(client):
    a = client.get("/api/analytics", params={"dataset": "SYNTHETIC", "days": 600, "window": 21}).json()
    assert a["summary"]["count"] == 599 and 0 <= a["normality"]["p_value"] <= 1
    assert len(a["autocorr"]["values"]) == 10
    assert client.get("/api/analytics", params={"dataset": "SYNTHETIC", "kind": "bad"}).status_code == 422
    assert client.get("/api/analytics", params={"dataset": "SYNTHETIC", "window": 2}).status_code == 422


def test_run_is_valid_json_and_consistent(client):
    r = client.post("/api/run", json={**BASE, "optimise": True})
    assert r.status_code == 200
    json.loads(r.text, parse_constant=lambda c: pytest.fail(f"non-standard JSON constant {c}"))  # no NaN/Infinity
    p = r.json()
    n = len(p["series"]["dates"])
    assert n == 900 and len(p["series"]["equity"]) == n and len(p["series"]["benchmark_equity"]) == n
    assert p["causality_violations"] == [] and p["oos_is_clean"] and p["selection"] == "train_only_grid_search"
    assert p["split_date"] in p["series"]["dates"]
    assert p["search"] and p["commentary"]
    assert p["series"]["equity"][-1] / p["config"]["initial_capital"] - 1 == pytest.approx(p["metrics"]["total_return"], abs=1e-3)


def test_run_fixed_params_flagged_not_clean(client):
    p = client.post("/api/run", json={**BASE, "optimise": False, "params": {"fast": 10, "slow": 40}}).json()
    assert p["params"]["fast"] == 10 and not p["oos_is_clean"] and p["search"] is None


def test_run_is_deterministic(client):
    a = client.post("/api/run", json=BASE).json()
    b = client.post("/api/run", json=BASE).json()
    assert a["metrics"] == b["metrics"] and a["fingerprint"] == b["fingerprint"]


def test_validation_errors(client):
    assert client.post("/api/run", json={**BASE, "strategy": "nope"}).status_code == 404
    assert client.post("/api/run", json={**BASE, "strategy": "buy_and_hold"}).status_code == 404
    assert client.post("/api/run", json={**BASE, "commission_bps": -1}).status_code == 422
    assert client.post("/api/run", json={**BASE, "execution": "same_bar"}).status_code == 422
    assert client.post("/api/run", json={**BASE, "optimise": False, "params": {"fast": 50, "slow": 20}}).status_code == 422
    assert client.post("/api/run", json={**BASE, "test_fraction": 0.99}).status_code == 422


def test_walk_forward(client):
    r = client.post("/api/walk_forward", json={**BASE, "train_bars": 300, "test_bars": 100})
    assert r.status_code == 200
    w = r.json()
    assert len(w["windows"]) == (900 - 400) // 100 + 1 and len(w["series"]["dates"]) == 100 * len(w["windows"])
    assert client.post("/api/walk_forward", json={**BASE, "train_bars": 5}).status_code == 422


def test_save_list_get_export_delete(client):
    saved = client.post("/api/experiments", json={**BASE, "name": "t1", "notes": "n"}).json()
    eid = saved["id"]
    assert eid == 1
    lst = client.get("/api/experiments").json()["experiments"]
    assert lst[0]["name"] == "t1"
    d = client.get(f"/api/experiments/{eid}").json()
    assert d["experiment"]["notes"] == "n" and "Out-of-sample" in d["markdown"] and len(d["series"]["dates"]) == 900
    assert client.get(f"/api/experiments/{eid}/export.md").text.startswith("# t1")
    assert client.get(f"/api/experiments/{eid}/export.equity").text.startswith("date,equity")
    assert client.get(f"/api/experiments/{eid}/export.trades").status_code == 200
    pdf = client.get(f"/api/experiments/{eid}/export.pdf")
    assert pdf.content.startswith(b"%PDF")
    assert client.get(f"/api/experiments/{eid}/export.exe").status_code == 404
    assert client.delete(f"/api/experiments/{eid}").status_code == 200
    assert client.get(f"/api/experiments/{eid}").status_code == 404
    assert client.delete(f"/api/experiments/{eid}").status_code == 404


def test_upload_roundtrip_and_validation(client):
    csv = "Date,Open,High,Low,Close,Volume\n" + "\n".join(
        f"2024-01-{d:02d},100,110,95,{100 + d % 5},1000" for d in range(1, 29)
    )
    r = client.post("/api/upload", params={"name": "my file!.csv"}, content=csv.encode())
    assert r.status_code == 200
    name = r.json()["name"]
    assert name == "upload:my_file_.csv"
    d = client.get("/api/data", params={"dataset": name}).json()
    assert d["n_bars"] == 28 and d["source"] == "upload"
    assert client.post("/api/upload", params={"name": "x.csv"}, content=b"foo,bar\n1,2\n").status_code == 422

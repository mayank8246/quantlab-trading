import json
import math
import sqlite3

import numpy as np
import pandas as pd
import pytest

from database.database import Database, get_code_version, sanitise
from engine.backtester import BacktestConfig
from engine.experiment import SELECTION_TRAIN_ONLY, SELECTION_USER, run_experiment
from engine.reports import experiment_markdown, experiment_pdf


@pytest.fixture
def db(tmp_path):
    return Database(tmp_path / "t.db")


def test_sanitise_handles_nan_inf_numpy_timestamps():
    out = sanitise({"a": float("nan"), "b": np.float64(1.5), "c": [float("inf"), 2], "d": pd.Timestamp("2024-01-02")})
    assert out == {"a": None, "b": 1.5, "c": [None, 2], "d": "2024-01-02T00:00:00"}
    json.dumps(out, allow_nan=False)  # strictly valid JSON


def test_experiment_roundtrip_through_sqlite(synth, db):
    out = run_experiment(synth, "SYNTH", "ma_crossover", {"fast": 10, "slow": 40}, BacktestConfig(), db=db, notes="hi")
    assert out.experiment_id == 1
    exp = db.get_experiment(1)
    assert exp["strategy"] == "ma_crossover" and exp["params"] == {"fast": 10, "slow": 40, "allow_short": False}
    assert exp["param_selection"] == SELECTION_USER
    assert exp["data_fingerprint"] == out.fingerprint and exp["n_bars"] == len(synth)
    assert exp["config"]["commission_bps"] == 1.0 and exp["notes"] == "hi"
    assert exp["code_version"].startswith(("git-", "src-"))
    assert exp["metrics"]["cagr"] == pytest.approx(out.metrics["cagr"])

    eq = db.load_equity(1)
    assert len(eq) == len(synth)
    np.testing.assert_allclose(eq["equity"].to_numpy(), out.result.equity.to_numpy())
    tr = db.load_trades(1)
    assert len(tr) == len(out.result.trades)
    assert tr["is_open"].dtype == bool
    assert db.list_experiments().iloc[0]["id"] == 1


def test_delete_cascades(synth, db):
    run_experiment(synth, "SYNTH", "momentum", {"lookback": 60}, db=db)
    assert db.delete_experiment(1) is True
    assert db.delete_experiment(1) is False
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM equity_curves").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM trades").fetchone()[0] == 0


def test_sql_injection_in_text_fields_is_inert(synth, db):
    nasty = "x'); DROP TABLE experiments;--"
    run_experiment(synth, nasty, "momentum", {"lookback": 60}, db=db, name=nasty, notes=nasty)
    assert db.get_experiment(1)["name"] == nasty
    with sqlite3.connect(db.path) as c:
        assert c.execute("SELECT COUNT(*) FROM experiments").fetchone()[0] == 1


def test_experiments_are_reproducible(synth):
    a = run_experiment(synth, "S", "ma_crossover", {"fast": 10, "slow": 40})
    b = run_experiment(synth, "S", "ma_crossover", {"fast": 10, "slow": 40})
    assert a.fingerprint == b.fingerprint
    assert a.metrics == b.metrics and a.out_of_sample == b.out_of_sample


def test_train_only_search_flags_clean_oos(synth):
    grid = {"fast": [5, 10], "slow": [40, 80]}
    out = run_experiment(synth, "S", "ma_crossover", optimise_grid=grid, test_fraction=0.3)
    assert out.selection == SELECTION_TRAIN_ONLY and out.oos_is_clean
    assert out.oos_search is not None and out.params["fast"] in (5, 10)
    assert out.causality_violations == []
    manual = run_experiment(synth, "S", "ma_crossover", {"fast": 10, "slow": 40})
    assert not manual.oos_is_clean  # user-chosen params -> OOS may be contaminated


def test_unknown_strategy_rejected(synth):
    with pytest.raises(KeyError):
        run_experiment(synth, "S", "nope")


def test_code_version_without_git_is_a_stable_source_hash(tmp_path):
    (tmp_path / "engine").mkdir()
    (tmp_path / "engine" / "a.py").write_text("x = 1")
    v1 = get_code_version(tmp_path)
    assert v1 == get_code_version(tmp_path) and v1.startswith("src-")
    (tmp_path / "engine" / "a.py").write_text("x = 2")
    assert get_code_version(tmp_path) != v1


def test_reports_render(synth, db):
    run_experiment(synth, "SYNTH", "ma_crossover", {"fast": 10, "slow": 40}, db=db)
    exp = db.get_experiment(1)
    md = experiment_markdown(exp)
    assert "Out-of-sample" in md and "do not guarantee" in md and exp["data_fingerprint"] in md
    pdf = experiment_pdf(exp, db.load_equity(1))
    assert pdf.startswith(b"%PDF") and len(pdf) > 5000
    assert not math.isnan(exp["metrics"]["total_return"])

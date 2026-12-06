"""SQLite storage for experiments.

Each experiment stores everything needed to reproduce it: dataset fingerprint and
date range, strategy and parameters, cost/execution assumptions, how parameters were
selected, the code version, and the resulting metrics, equity curve and trades.
All SQL uses bound parameters (no string-built queries).
"""

from __future__ import annotations

import hashlib
import json
import math
import sqlite3
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB_PATH = ROOT / "data" / "quantlab.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS experiments (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at            TEXT NOT NULL,
    name                  TEXT NOT NULL,
    symbol                TEXT NOT NULL,
    strategy              TEXT NOT NULL,
    params_json           TEXT NOT NULL,
    config_json           TEXT NOT NULL,
    param_selection       TEXT NOT NULL,
    data_fingerprint      TEXT NOT NULL,
    data_start            TEXT NOT NULL,
    data_end              TEXT NOT NULL,
    n_bars                INTEGER NOT NULL,
    split_date            TEXT,
    code_version          TEXT NOT NULL,
    metrics_json          TEXT NOT NULL,
    in_sample_json        TEXT,
    out_of_sample_json    TEXT,
    benchmark_json        TEXT,
    notes                 TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS equity_curves (
    experiment_id    INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    date             TEXT NOT NULL,
    equity           REAL NOT NULL,
    benchmark_equity REAL,
    drawdown         REAL,
    position         REAL,
    PRIMARY KEY (experiment_id, date)
);
CREATE TABLE IF NOT EXISTS trades (
    experiment_id INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    entry_date    TEXT NOT NULL,
    exit_date     TEXT NOT NULL,
    side          TEXT NOT NULL,
    entry_price   REAL NOT NULL,
    exit_price    REAL NOT NULL,
    bars_held     INTEGER NOT NULL,
    return        REAL NOT NULL,
    is_open       INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_trades_experiment ON trades(experiment_id);
"""

_JSON_FIELDS = {
    "params_json": "params",
    "config_json": "config",
    "metrics_json": "metrics",
    "in_sample_json": "in_sample",
    "out_of_sample_json": "out_of_sample",
    "benchmark_json": "benchmark",
}


def sanitise(obj):
    """Make nested data JSON-safe: NaN/inf -> None, numpy scalars -> Python."""
    if isinstance(obj, dict):
        return {str(k): sanitise(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitise(v) for v in obj]
    if hasattr(obj, "item") and not isinstance(obj, (str, bytes)):
        try:
            obj = obj.item()
        except (ValueError, AttributeError):
            pass
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    return obj


def _dumps(obj) -> str | None:
    return None if obj is None else json.dumps(sanitise(obj), sort_keys=True)


def get_code_version(root: Path = ROOT) -> str:
    """Git commit (``-dirty`` if uncommitted changes) or a hash of the source files."""
    try:
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout.strip()
        dirty = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout.strip()
        if head:
            return f"git-{head}" + ("-dirty" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        pass
    h = hashlib.sha256()
    for folder in ("engine", "database"):
        for path in sorted((root / folder).glob("*.py")):
            h.update(path.name.encode())
            h.update(path.read_bytes())
    return "src-" + h.hexdigest()[:12]


class Database:
    def __init__(self, path: str | Path = DEFAULT_DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ------------------------------------------------------------------ write
    def save_experiment(
        self,
        *,
        name: str,
        symbol: str,
        strategy: str,
        params: dict,
        config: dict,
        param_selection: str,
        data_fingerprint: str,
        data_start: str,
        data_end: str,
        n_bars: int,
        metrics: dict,
        equity: pd.DataFrame,
        trades: pd.DataFrame,
        split_date: str | None = None,
        in_sample: dict | None = None,
        out_of_sample: dict | None = None,
        benchmark: dict | None = None,
        notes: str = "",
        code_version: str | None = None,
    ) -> int:
        code_version = code_version or get_code_version()
        created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self.connect() as conn:
            cur = conn.execute(
                """INSERT INTO experiments
                   (created_at, name, symbol, strategy, params_json, config_json, param_selection,
                    data_fingerprint, data_start, data_end, n_bars, split_date, code_version,
                    metrics_json, in_sample_json, out_of_sample_json, benchmark_json, notes)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    created, name, symbol, strategy, _dumps(params), _dumps(config), param_selection,
                    data_fingerprint, data_start, data_end, int(n_bars), split_date, code_version,
                    _dumps(metrics), _dumps(in_sample), _dumps(out_of_sample), _dumps(benchmark), notes,
                ),
            )
            exp_id = int(cur.lastrowid)

            eq = equity.copy()
            eq_rows = [
                (
                    exp_id,
                    pd.Timestamp(idx).strftime("%Y-%m-%d"),
                    float(row["equity"]),
                    _opt(row.get("benchmark_equity")),
                    _opt(row.get("drawdown")),
                    _opt(row.get("position")),
                )
                for idx, row in eq.iterrows()
            ]
            conn.executemany("INSERT INTO equity_curves VALUES (?,?,?,?,?,?)", eq_rows)

            if trades is not None and len(trades):
                conn.executemany(
                    "INSERT INTO trades VALUES (?,?,?,?,?,?,?,?,?)",
                    [
                        (
                            exp_id,
                            pd.Timestamp(t["entry_date"]).strftime("%Y-%m-%d"),
                            pd.Timestamp(t["exit_date"]).strftime("%Y-%m-%d"),
                            t["side"],
                            float(t["entry_price"]),
                            float(t["exit_price"]),
                            int(t["bars_held"]),
                            float(t["return"]),
                            int(bool(t["is_open"])),
                        )
                        for t in trades.to_dict("records")
                    ],
                )
        return exp_id

    def delete_experiment(self, exp_id: int) -> bool:
        with self.connect() as conn:
            cur = conn.execute("DELETE FROM experiments WHERE id = ?", (int(exp_id),))
            return cur.rowcount > 0

    # ------------------------------------------------------------------- read
    def list_experiments(self) -> pd.DataFrame:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT id, created_at, name, symbol, strategy, params_json, param_selection, "
                "data_start, data_end, n_bars, code_version, metrics_json, out_of_sample_json "
                "FROM experiments ORDER BY id DESC"
            ).fetchall()
        records = []
        for r in rows:
            m = json.loads(r["metrics_json"])
            oos = json.loads(r["out_of_sample_json"]) if r["out_of_sample_json"] else {}
            records.append(
                {
                    "id": r["id"],
                    "created_at": r["created_at"],
                    "name": r["name"],
                    "symbol": r["symbol"],
                    "strategy": r["strategy"],
                    "params": r["params_json"],
                    "selection": r["param_selection"],
                    "period": f"{r['data_start']} → {r['data_end']}",
                    "code_version": r["code_version"],
                    "cagr": m.get("cagr"),
                    "sharpe": m.get("sharpe"),
                    "max_drawdown": m.get("max_drawdown"),
                    "oos_sharpe": oos.get("sharpe"),
                }
            )
        return pd.DataFrame(records)

    def get_experiment(self, exp_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM experiments WHERE id = ?", (int(exp_id),)).fetchone()
        if row is None:
            return None
        out = dict(row)
        for col, key in _JSON_FIELDS.items():
            raw = out.pop(col)
            out[key] = json.loads(raw) if raw else None
        return out

    def load_equity(self, exp_id: int) -> pd.DataFrame:
        with self.connect() as conn:
            df = pd.read_sql_query(
                "SELECT date, equity, benchmark_equity, drawdown, position FROM equity_curves "
                "WHERE experiment_id = ? ORDER BY date",
                conn,
                params=(int(exp_id),),
            )
        df["date"] = pd.to_datetime(df["date"])
        return df.set_index("date")

    def load_trades(self, exp_id: int) -> pd.DataFrame:
        with self.connect() as conn:
            df = pd.read_sql_query(
                "SELECT entry_date, exit_date, side, entry_price, exit_price, bars_held, "
                'return, is_open FROM trades WHERE experiment_id = ? ORDER BY rowid',
                conn,
                params=(int(exp_id),),
            )
        df["is_open"] = df["is_open"].astype(bool)
        return df


def _opt(value):
    if value is None:
        return None
    v = float(value)
    return None if math.isnan(v) else v

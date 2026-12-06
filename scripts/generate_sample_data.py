"""Generate reproducible synthetic sample data into data/raw.

    python scripts/generate_sample_data.py

Creates four correlated instruments (ALPHA..DELTA) plus ``ALPHA_dirty_demo.csv`` which
contains deliberate defects (duplicates, NaNs, invalid prices) to demonstrate the
Market Data Engine. The data is SIMULATED: it is a random walk with volatility regimes,
so it contains no exploitable pattern by design.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.data_engine import generate_synthetic_universe, make_dirty  # noqa: E402


def main() -> None:
    raw = ROOT / "data" / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    universe = generate_synthetic_universe(["ALPHA", "BETA", "GAMMA", "DELTA"], n_days=1500, seed=42)
    for symbol, frame in universe.items():
        frame.to_csv(raw / f"{symbol}.csv")
        print(f"wrote {raw / (symbol + '.csv')}  ({len(frame)} rows)")
    dirty = make_dirty(universe["ALPHA"])
    dirty.to_csv(raw / "ALPHA_dirty_demo.csv", index=False)
    print(f"wrote {raw / 'ALPHA_dirty_demo.csv'}  ({len(dirty)} rows, intentionally dirty)")


if __name__ == "__main__":
    main()

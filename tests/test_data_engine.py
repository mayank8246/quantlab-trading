import numpy as np
import pandas as pd
import pytest

from engine.data_engine import (
    clean_ohlcv,
    data_fingerprint,
    file_sha256,
    generate_synthetic_ohlcv,
    generate_synthetic_universe,
    load_ohlcv,
    make_dirty,
    normalise_columns,
    process_file,
    validate_ohlcv,
)


def dirty_frame():
    rows = [
        # date,        open, high, low, close, volume
        ("2024-01-08", 100, 101, 99, 100, np.nan),  # missing volume
        ("2024-01-01", 100, 101, 99, 100, 1000),
        ("2024-01-02", 100, 101, 99, np.nan, 1000),  # missing close
        ("2024-01-03", 100, 101, 99, 100, 1000),  # duplicated date (older version)
        ("2024-01-03", 100, 102, 99, 101, 1000),  # duplicated date (kept: last)
        ("2024-01-04", 100, 99, 101, 100, 1000),  # high < low
        ("2024-01-05", -1, 101, 99, 100, 1000),  # non-positive price
    ]
    return normalise_columns(pd.DataFrame(rows, columns=["Date", "Open", "High", "Low", "Close", "Volume"]))


def test_validation_counts_exact_issues():
    rep = validate_ohlcv(dirty_frame())
    assert rep.n_rows == 7
    assert rep.duplicate_dates == 1
    assert rep.missing_values["close"] == 1
    assert rep.missing_values["volume"] == 1
    assert rep.invalid_prices == 2
    assert rep.is_sorted is False
    assert not rep.is_clean


def test_cleaning_policy_and_result_passes_validation():
    raw = dirty_frame()
    raw_copy = raw.copy()
    clean, log = clean_ohlcv(raw)

    pd.testing.assert_frame_equal(raw, raw_copy)  # input untouched
    assert list(clean.index.strftime("%Y-%m-%d")) == ["2024-01-01", "2024-01-03", "2024-01-08"]
    assert clean.loc["2024-01-03", "close"] == 101  # last duplicate kept
    assert clean.loc["2024-01-08", "volume"] == 0  # missing volume -> 0
    assert log["dropped_duplicate_dates"] == 1
    assert log["dropped_missing_prices"] == 1
    assert log["dropped_invalid_prices"] == 2
    assert log["filled_missing_volume"] == 1
    assert log["rows_in"] == 7 and log["rows_out"] == 3
    assert validate_ohlcv(clean).is_clean


def test_no_forward_fill_of_prices():
    clean, _ = clean_ohlcv(dirty_frame())
    assert pd.Timestamp("2024-01-02") not in clean.index  # missing day stays missing


def test_adjusted_close_option():
    df = pd.DataFrame(
        {"Date": ["2024-01-01", "2024-01-02"], "Open": [100, 100], "High": [110, 110], "Low": [90, 90],
         "Close": [100, 100], "Adj Close": [50, 100], "Volume": [1, 1]}
    )
    clean, _ = clean_ohlcv(normalise_columns(df), use_adjusted=True)
    assert clean["close"].tolist() == [50, 100]
    assert clean["high"].tolist() == [55, 110]


def test_missing_columns_raise():
    with pytest.raises(ValueError):
        normalise_columns(pd.DataFrame({"Date": [1], "Close": [1]}))
    with pytest.raises(ValueError):
        normalise_columns(pd.DataFrame({"Open": [1], "High": [1], "Low": [1], "Close": [1], "Volume": [1]}))


def test_raw_file_is_never_modified(tmp_path):
    raw_dir, proc_dir = tmp_path / "raw", tmp_path / "processed"
    raw_dir.mkdir()
    base = generate_synthetic_ohlcv(300, seed=1)
    path = raw_dir / "x.csv"
    make_dirty(base).to_csv(path, index=False)

    before = file_sha256(path)
    out = process_file(path, proc_dir)
    assert file_sha256(path) == before
    assert out["output_path"].parent == proc_dir
    assert not out["report"].is_clean
    assert validate_ohlcv(load_ohlcv(out["output_path"])).is_clean


def test_process_file_refuses_to_write_into_raw_folder(tmp_path):
    base = generate_synthetic_ohlcv(50, seed=1)
    p = tmp_path / "a.csv"
    base.to_csv(p)
    with pytest.raises(ValueError):
        process_file(p, tmp_path)


def test_synthetic_is_valid_and_reproducible():
    a = generate_synthetic_ohlcv(800, seed=5)
    b = generate_synthetic_ohlcv(800, seed=5)
    c = generate_synthetic_ohlcv(800, seed=6)
    pd.testing.assert_frame_equal(a, b)
    assert not a.equals(c)
    assert validate_ohlcv(a).is_clean
    assert data_fingerprint(a) == data_fingerprint(b) != data_fingerprint(c)


def test_synthetic_universe_correlation():
    u = generate_synthetic_universe(["A", "B", "C"], n_days=5000, seed=3, correlation=0.5)
    rets = pd.DataFrame({k: np.log(v["close"]).diff() for k, v in u.items()}).dropna()
    off_diag = rets.corr().to_numpy()[np.triu_indices(3, 1)]
    assert np.all(np.abs(off_diag - 0.5) < 0.1)


def test_synthetic_rejects_bad_inputs():
    with pytest.raises(ValueError):
        generate_synthetic_universe(["A", "B"], n_days=1)
    with pytest.raises(ValueError):
        generate_synthetic_universe(["A", "B"], n_days=100, correlation=1.0)

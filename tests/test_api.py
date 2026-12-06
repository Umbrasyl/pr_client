"""Against the running backend (skipped when it isn't reachable or no key is configured)."""

import polars as pl
import pytest

import prime_radiant as pr

try:
    pr.me()
    LIVE = True
except Exception:  # noqa: BLE001
    LIVE = False

pytestmark = pytest.mark.skipif(not LIVE, reason="backend not reachable or no API key")


def test_me_and_symbols():
    assert pr.me()["role"] == "researcher"
    s = pr.symbols()
    assert {"AAPL", "BRK.B", "TWTR"} <= set(s["symbol"])


def test_daily_split_adjustment():
    raw = pr.bars("AAPL", "2020-08-27", "2020-09-01", adjust="none")
    adj = pr.bars("AAPL", "2020-08-27", "2020-09-01")
    assert raw.columns[0] == "date" and raw["date"].dtype == pl.Date
    assert raw["close"][1] == 499.23
    assert abs(adj["close"][1] - 499.23 / 4) < 1e-9


def test_intraday_new_york_time_and_multi_symbol():
    df = pr.bars(["AAPL", "SPY"], "2024-03-08", "2024-03-11", freq="1h")
    assert df.columns[:2] == ["symbol", "ts"]
    assert df["ts"].dtype.time_zone == "America/New_York"
    first = df.filter(pl.col("symbol") == "AAPL")["ts"][0]
    assert (first.hour, first.minute) == (9, 30)


def test_errors_are_explained():
    with pytest.raises(pr.PrimeRadiantError, match="unknown symbol"):
        pr.bars("NOPE", "2024")

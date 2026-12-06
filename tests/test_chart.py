import datetime as dt

import numpy as np
import polars as pl
import pytest

import prime_radiant as pr
from prime_radiant.chart import _chart_time


def frame(intraday=True):
    if intraday:
        ts = pl.datetime_range(
            dt.datetime(2024, 1, 2, 14, 30), dt.datetime(2024, 1, 2, 14, 34), "1m", time_zone="UTC", eager=True
        ).dt.convert_time_zone("America/New_York")
        col = {"ts": ts}
    else:
        col = {"date": pl.date_range(dt.date(2024, 1, 2), dt.date(2024, 1, 6), "1d", eager=True)}
    return pl.DataFrame({**col, "open": [1.0, 2, 3, 4, 5], "high": [2.0] * 5, "low": [0.5] * 5,
                         "close": [1.5, 2.5, 2.0, 4.5, 4.0], "volume": [10.0] * 5})


def test_times_are_market_wall_clock():
    t = _chart_time(frame()["ts"])
    # 14:30 UTC = 09:30 New York, shown as 09:30.
    assert t[0] == dt.datetime(2024, 1, 2, 9, 30, tzinfo=dt.UTC).timestamp()
    d = _chart_time(frame(False)["date"])
    assert d[0] == dt.datetime(2024, 1, 2, tzinfo=dt.UTC).timestamp()


def test_packs_columns_and_overlays():
    df = frame()
    w = pr.chart(df, "T", overlays={"mid": (df["high"] + df["low"]) / 2})
    arr = np.frombuffer(w.data, dtype="<f8").reshape(len(w.layout["columns"]), -1)
    assert w.layout["n"] == 5 and w.layout["intraday"]
    assert list(arr[w.layout["columns"].index("close")]) == [1.5, 2.5, 2.0, 4.5, 4.0]
    assert np.allclose(arr[-1], 1.25)
    assert "LightweightCharts" in w._esm and "export default" in w._esm


def test_markers_converted_and_sorted():
    df = frame()
    t1 = df["ts"][3]
    w = pr.chart(df, markers=[{"time": t1, "position": "aboveBar", "shape": "arrowDown"},
                              {"time": df["ts"][1], "position": "belowBar", "shape": "arrowUp"}])
    assert [m["shape"] for m in w.markers] == ["arrowUp", "arrowDown"]
    assert w.markers[1]["time"] == dt.datetime(2024, 1, 2, 9, 33, tzinfo=dt.UTC).timestamp()


def test_rejects_multiple_symbols_and_bad_overlays():
    df = pl.concat([frame().insert_column(0, pl.lit(s).alias("symbol")) for s in "AB"])
    with pytest.raises(ValueError, match="one symbol"):
        pr.chart(df)
    with pytest.raises(ValueError, match="overlay"):
        pr.chart(frame(), overlays={"x": pl.Series([1.0])})

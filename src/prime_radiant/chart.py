"""Candlestick charts in marimo, Jupyter and VS Code (anywidget + Lightweight Charts v5).

    pr.chart(df)                                       # candles + volume
    pr.chart(df, overlays={"SMA 20": df["close"].rolling_mean(20)})
    pr.chart(df, markers=[{"time": ts, "position": "belowBar", "shape": "arrowUp", "text": "buy"}])

In marimo, wrap it to make it reactive: ``mo.ui.anywidget(pr.chart(df))``.
"""

from __future__ import annotations

import datetime as dt
from importlib import resources
from typing import Any

import anywidget
import numpy as np
import polars as pl
import traitlets

_STATIC = resources.files("prime_radiant") / "static"
_ESM = (_STATIC / "lightweight-charts.standalone.production.js").read_text() + "\n" + (_STATIC / "chart.js").read_text()


class CandleChart(anywidget.AnyWidget):
    _esm = _ESM
    data = traitlets.Bytes(b"").tag(sync=True)
    layout = traitlets.Dict({}).tag(sync=True)
    markers = traitlets.List([]).tag(sync=True)
    height = traitlets.Int(480).tag(sync=True)
    theme = traitlets.Unicode("light").tag(sync=True)


def _chart_time(s: pl.Series) -> np.ndarray:
    """Seconds for Lightweight Charts, which shows times as UTC: so pass the market's
    wall-clock time (e.g. 09:30 New York) as if it were UTC."""
    if s.dtype == pl.Date:
        return s.cast(pl.Datetime("us")).dt.epoch("s").to_numpy().astype(np.float64)
    if isinstance(s.dtype, pl.Datetime):
        if s.dtype.time_zone is not None:
            s = s.dt.replace_time_zone(None)  # keep wall clock, drop the zone
        return s.dt.epoch("s").to_numpy().astype(np.float64)
    raise TypeError(f"time column must be Date or Datetime, got {s.dtype}")


def _marker_time(t: Any, tz: str | None) -> float:
    if isinstance(t, dt.datetime):
        if t.tzinfo is not None and tz:
            from zoneinfo import ZoneInfo

            t = t.astimezone(ZoneInfo(tz))
        return float(t.replace(tzinfo=dt.UTC).timestamp())
    if isinstance(t, dt.date):
        return float(dt.datetime(t.year, t.month, t.day, tzinfo=dt.UTC).timestamp())
    return float(t)


def chart(
    df: pl.DataFrame,
    title: str | None = None,
    *,
    volume: bool = True,
    overlays: dict[str, pl.Series | str] | None = None,
    markers: list[dict] | None = None,
    height: int = 480,
    theme: str = "light",
) -> CandleChart:
    """Chart a frame from ``pr.bars`` (one symbol): candlesticks, optional volume pane,
    line overlays (a Series aligned with ``df``, or a column name) and markers
    (``time`` plus Lightweight Charts marker fields: position, shape, color, text)."""
    if "symbol" in df.columns and df["symbol"].n_unique() > 1:
        raise ValueError("chart one symbol at a time: filter with df.filter(pl.col('symbol') == 'AAPL')")
    time_col = "ts" if "ts" in df.columns else "date"
    if time_col not in df.columns:
        raise ValueError("expected a `ts` or `date` column (a frame from pr.bars)")

    overlays = overlays or {}
    extra = {}
    for i, (name, s) in enumerate(overlays.items()):
        series = df[s] if isinstance(s, str) else s
        if len(series) != df.height:
            raise ValueError(f"overlay {name!r} has {len(series)} values, the frame has {df.height}")
        extra[f"__ov{i}"] = series.cast(pl.Float64)
    frame = df.with_columns(**extra) if extra else df
    # Lightweight Charts needs strictly increasing, unique times.
    frame = frame.sort(time_col).unique(subset=time_col, keep="last", maintain_order=True)

    columns = ["time", "open", "high", "low", "close", "volume", *extra.keys()]
    arrays = [_chart_time(frame[time_col])] + [
        frame[c].cast(pl.Float64).fill_null(float("nan")).to_numpy() for c in columns[1:]
    ]
    packed = np.concatenate(arrays).astype("<f8").tobytes()  # column-major

    tz = frame[time_col].dtype.time_zone if isinstance(frame[time_col].dtype, pl.Datetime) else None
    marks = sorted(
        ({**m, "time": _marker_time(m["time"], tz)} for m in (markers or [])),
        key=lambda m: m["time"],
    )
    return CandleChart(
        data=packed,
        layout={
            "n": frame.height,
            "columns": columns,
            "intraday": time_col == "ts",
            "volume": volume,
            "overlays": [{"name": n, "col": f"__ov{i}"} for i, n in enumerate(overlays)],
            "title": title or "",
        },
        markers=marks,
        height=height,
        theme=theme,
    )

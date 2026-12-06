"""Prime Radiant research client.

    import prime_radiant as pr
    df = pr.bars("AAPL", "2020", "2024", freq="5min")      # split-adjusted, NY time
    pr.chart(df, title="AAPL 5 min")                       # candlesticks + volume

Market data is licensed for personal use by the two researchers only: don't share
raw bars or export them anywhere others can read them.
"""

from __future__ import annotations

from .chart import CandleChart, chart
from .client import Client, PrimeRadiantError, connect, default_client


def me() -> dict:
    return default_client().me()


def symbols(prefix: str | None = None):
    return default_client().symbols(prefix)


def bars(symbol, start, end=None, freq="1d", adjust="splits", session="regular", tz="America/New_York"):
    return default_client().bars(symbol, start, end, freq=freq, adjust=adjust, session=session, tz=tz)


bars.__doc__ = Client.bars.__doc__


def corporate_actions(symbol: str):
    return default_client().corporate_actions(symbol)


__all__ = [
    "CandleChart",
    "Client",
    "PrimeRadiantError",
    "bars",
    "chart",
    "connect",
    "corporate_actions",
    "me",
    "symbols",
]

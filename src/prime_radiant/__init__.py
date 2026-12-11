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
from .journal import journal_stats


def me() -> dict:
    return default_client().me()


def symbols(prefix: str | None = None):
    return default_client().symbols(prefix)


def bars(symbol, start, end=None, freq="1d", adjust="splits", session="regular", tz="America/New_York"):
    return default_client().bars(symbol, start, end, freq=freq, adjust=adjust, session=session, tz=tz)


bars.__doc__ = Client.bars.__doc__


def corporate_actions(symbol: str):
    return default_client().corporate_actions(symbol)


# -- the journal (see prime_radiant.journal) --------------------------------------


def plays(*args, **kwargs):
    return default_client().plays(*args, **kwargs)


def play(*args, **kwargs):
    return default_client().play(*args, **kwargs)


def new_play(*args, **kwargs):
    return default_client().new_play(*args, **kwargs)


def update_play(*args, **kwargs):
    return default_client().update_play(*args, **kwargs)


def delete_play(*args, **kwargs):
    return default_client().delete_play(*args, **kwargs)


def cancel_play(*args, **kwargs):
    return default_client().cancel_play(*args, **kwargs)


def fill(*args, **kwargs):
    return default_client().fill(*args, **kwargs)


def delete_fill(*args, **kwargs):
    return default_client().delete_fill(*args, **kwargs)


def note(*args, **kwargs):
    return default_client().note(*args, **kwargs)


def review(*args, **kwargs):
    return default_client().review(*args, **kwargs)


def context(*args, **kwargs):
    return default_client().context(*args, **kwargs)


def plans(*args, **kwargs):
    return default_client().plans(*args, **kwargs)


def plan(*args, **kwargs):
    return default_client().plan(*args, **kwargs)


def watchlists(*args, **kwargs):
    return default_client().watchlists(*args, **kwargs)


def watchlist(*args, **kwargs):
    return default_client().watchlist(*args, **kwargs)


def delete_watchlist(*args, **kwargs):
    return default_client().delete_watchlist(*args, **kwargs)


for _f in (
    plays,
    play,
    new_play,
    update_play,
    delete_play,
    cancel_play,
    fill,
    delete_fill,
    note,
    review,
    context,
    plans,
    plan,
    watchlists,
    watchlist,
    delete_watchlist,
):
    _f.__doc__ = getattr(Client, _f.__name__).__doc__

__all__ = [
    "journal_stats",
    "CandleChart",
    "Client",
    "PrimeRadiantError",
    "bars",
    "chart",
    "connect",
    "corporate_actions",
    "me",
    "symbols",
    # journal
    "cancel_play",
    "context",
    "delete_fill",
    "delete_play",
    "delete_watchlist",
    "fill",
    "new_play",
    "note",
    "plan",
    "plans",
    "play",
    "plays",
    "review",
    "update_play",
    "watchlist",
    "watchlists",
]

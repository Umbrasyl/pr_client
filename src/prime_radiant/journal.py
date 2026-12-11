"""The trading journal (Phase 3): plays, their fills, notes, reviews, plans and watchlists.

    import prime_radiant as pr
    p = pr.new_play("AAPL", "long", "Reclaimed the 50-day; buy the retest.",
                    entry=230, stop=224, target=245, size=50, setup="reclaim", conviction=3)
    pr.fill(p["id"], "buy", 50, 230.4)           # opens the play
    pr.fill(p["id"], "sell", 50, 241.0)          # flat again: closed, P&L and R computed
    pr.review(p["id"], "Took profit before target; fine.", followed_plan=True, grade=4)
    pr.journal_stats(pr.plays(status="closed"))  # win rate, average R, by setup

Prices are as traded (raw), like the broker shows them. Once a play has fills its plan is
frozen: write what changed in a note instead. Everyone sees every play; only the author
changes a play or its fills.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable
from typing import TYPE_CHECKING, Literal

import polars as pl

if TYPE_CHECKING:
    from .client import Client

Direction = Literal["long", "short"]
Status = Literal["idea", "planned", "open", "closed", "cancelled"]
Period = Literal["day", "week", "month"]

_TIMES = ["created_at", "updated_at", "opened_at", "closed_at", "first_fill_at", "last_fill_at"]
_MARKET_TZ = "America/New_York"


def _date(d) -> str | None:
    if d is None:
        return None
    if isinstance(d, dt.datetime):
        return d.date().isoformat()
    if isinstance(d, dt.date):
        return d.isoformat()
    return str(d)


def _timestamp(t: dt.datetime | str | None) -> str | None:
    if t is None or isinstance(t, str):
        return t
    if t.tzinfo is None:
        raise ValueError("give executed_at with a timezone, e.g. datetime(..., tzinfo=ZoneInfo('America/New_York'))")
    return t.isoformat()


def _compact(d: dict) -> dict:
    return {k: v for k, v in d.items() if v is not None}


def plays_frame(rows: list[dict]) -> pl.DataFrame:
    """One row per play, with the fill summary as columns (``position``, ``realized_pnl``,
    ``r_multiple``, ...). The market snapshot stays in ``pr.play(id)["context"]``."""
    flat = [
        {**{k: v for k, v in r.items() if k not in ("summary", "context")}, **(r.get("summary") or {})}
        for r in rows
    ]
    if not flat:
        return pl.DataFrame()
    df = pl.DataFrame(flat, infer_schema_length=None)
    return df.with_columns(
        pl.col(c).str.to_datetime(time_zone="UTC").dt.convert_time_zone(_MARKET_TZ)
        for c in _TIMES
        if c in df.columns and df[c].dtype == pl.String
    )


def journal_stats(plays: pl.DataFrame, by: str | list[str] | None = "setup") -> pl.DataFrame:
    """Closed plays summarized: count, win rate, average and total R, P&L.

    ``by``: a column (or columns) to group by, e.g. ``"setup"``, ``"user"``, ``"direction"``;
    ``None`` for one overall row. Plays without a stop have no R and are left out of R stats.
    """
    if plays.is_empty():
        return pl.DataFrame()
    closed = plays.filter(pl.col("status") == "closed")
    aggs = [
        pl.len().alias("plays"),
        (pl.col("realized_pnl") > 0).mean().round(3).alias("win_rate"),
        pl.col("r_multiple").mean().round(2).alias("avg_r"),
        pl.col("r_multiple").sum().round(2).alias("total_r"),
        pl.col("realized_pnl").sum().round(2).alias("pnl"),
        pl.col("realized_pnl").filter(pl.col("realized_pnl") > 0).mean().round(2).alias("avg_win"),
        pl.col("realized_pnl").filter(pl.col("realized_pnl") <= 0).mean().round(2).alias("avg_loss"),
    ]
    if by is None:
        return closed.select(aggs)
    keys = [by] if isinstance(by, str) else by
    return closed.group_by(keys).agg(aggs).sort("plays", descending=True)


class JournalMixin:
    """Journal methods for :class:`~prime_radiant.client.Client`."""

    def _send(self: Client, method: str, path: str, *, params: dict | None = None, json: dict | None = None):
        return self._request(method, path, params=params or {}, json=json)

    # -- plays -----------------------------------------------------------------------

    def plays(
        self: Client,
        *,
        user: str | None = None,
        status: Status | None = None,
        symbol: str | None = None,
        setup: str | None = None,
        account: Literal["paper", "live"] | None = None,
        start=None,
        end=None,
        limit: int | None = None,
    ) -> pl.DataFrame:
        """Plays, newest first, filtered by author, status, symbol, setup, account and the
        date they were written (``start`` / ``end`` like ``bars``)."""
        rows = self._send(
            "GET",
            "/v1/plays",
            params={
                "user": user,
                "status": status,
                "symbol": symbol,
                "setup": setup,
                "account": account,
                "from": _date(start),
                "to": _date(end),
                "limit": limit,
            },
        ).json()
        return plays_frame(rows)

    def play(self: Client, play_id: int) -> dict:
        """One play with its summary, fills, notes, reviews and market snapshot."""
        return self._send("GET", f"/v1/plays/{play_id}").json()

    def new_play(
        self: Client,
        symbol: str,
        direction: Direction,
        thesis: str,
        *,
        entry: float | None = None,
        stop: float | None = None,
        target: float | None = None,
        size: float | None = None,
        setup: str | None = None,
        tags: Iterable[str] = (),
        conviction: int | None = None,
        horizon: Literal["intraday", "swing", "position"] | None = None,
        account: Literal["paper", "live"] = "paper",
        status: Literal["idea", "planned"] | None = None,
    ) -> dict:
        """Write down a play before taking it. ``status`` defaults to ``planned`` when entry
        and stop are given, else ``idea``. The market snapshot is taken now."""
        if status is None:
            status = "planned" if entry is not None and stop is not None else "idea"
        body = _compact(
            {
                "symbol": symbol,
                "direction": direction,
                "thesis": thesis,
                "status": status,
                "account": account,
                "horizon": horizon,
                "setup": setup,
                "tags": list(tags),
                "planned_entry": entry,
                "planned_stop": stop,
                "planned_target": target,
                "planned_size": size,
                "conviction": conviction,
            }
        )
        return self._send("POST", "/v1/plays", json=body).json()

    def update_play(self: Client, play_id: int, **fields) -> dict:
        """Change a play you wrote: ``status`` (idea / planned / cancelled), ``thesis``,
        ``setup``, ``tags``, ``conviction``, ``horizon``, ``account``, ``entry``, ``stop``,
        ``target``, ``size``. After the first fill only ``tags`` can change."""
        renames = {"entry": "planned_entry", "stop": "planned_stop", "target": "planned_target", "size": "planned_size"}
        body = {renames.get(k, k): (list(v) if k == "tags" else v) for k, v in fields.items()}
        return self._send("PATCH", f"/v1/plays/{play_id}", json=body).json()

    def delete_play(self: Client, play_id: int) -> None:
        """Delete a mistaken entry of yours. Only plays that never had fills."""
        self._send("DELETE", f"/v1/plays/{play_id}")

    def cancel_play(self: Client, play_id: int) -> dict:
        """Mark an idea or planned play as not taken."""
        return self.update_play(play_id, status="cancelled")

    def fill(
        self: Client,
        play_id: int,
        side: Literal["buy", "sell"],
        quantity: float,
        price: float,
        *,
        fees: float = 0.0,
        at: dt.datetime | str | None = None,
        note: str | None = None,
    ) -> dict:
        """Record an execution (``at`` defaults to now). The first fill opens the play;
        getting flat closes it. Returns the updated play."""
        body = _compact(
            {
                "side": side,
                "quantity": quantity,
                "price": price,
                "fees": fees,
                "executed_at": _timestamp(at),
                "note": note,
            }
        )
        return self._send("POST", f"/v1/plays/{play_id}/executions", json=body).json()

    def delete_fill(self: Client, play_id: int, execution_id: int) -> dict:
        """Remove a mistyped execution. Returns the updated play."""
        return self._send("DELETE", f"/v1/plays/{play_id}/executions/{execution_id}").json()

    def note(self: Client, play_id: int, body: str) -> dict:
        """Add a note to any play ("moved stop to breakeven because ...")."""
        return self._send("POST", f"/v1/plays/{play_id}/notes", json={"body": body}).json()

    def review(
        self: Client,
        play_id: int,
        lesson: str,
        *,
        followed_plan: bool | None = None,
        grade: int | None = None,
        mistakes: Iterable[str] = (),
        body: str | None = None,
    ) -> dict:
        """Review any play. ``grade`` 1–5 rates the decision, not the outcome; ``mistakes``
        are tags like ``"chased"`` or ``"moved-stop"``."""
        payload = _compact(
            {
                "lesson": lesson,
                "followed_plan": followed_plan,
                "grade": grade,
                "mistakes": list(mistakes),
                "body": body,
            }
        )
        return self._send("POST", f"/v1/plays/{play_id}/reviews", json=payload).json()

    def context(self: Client, symbol: str, as_of=None) -> dict:
        """The market snapshot a play on ``symbol`` would get (or got on ``as_of``)."""
        return self._send("GET", "/v1/context", params={"symbol": symbol, "as_of": _date(as_of)}).json()

    # -- plans -----------------------------------------------------------------------

    def plans(
        self: Client,
        *,
        user: str | None = None,
        period: Period | None = None,
        start=None,
        end=None,
    ) -> pl.DataFrame:
        """Written plans, newest first."""
        rows = self._send(
            "GET",
            "/v1/plans",
            params={"user": user, "period": period, "from": _date(start), "to": _date(end)},
        ).json()
        if not rows:
            return pl.DataFrame()
        return pl.DataFrame(rows, infer_schema_length=None).with_columns(pl.col("starts_on").str.to_date())

    def plan(self: Client, period: Period, body: str, day=None) -> dict:
        """Write (or rewrite) your plan for the day / week / month containing ``day``
        (default today)."""
        day = _date(day) or dt.date.today().isoformat()
        return self._send("PUT", f"/v1/plans/{period}/{day}", json={"body": body}).json()

    # -- watchlists ------------------------------------------------------------------

    def watchlists(self: Client, user: str | None = None) -> dict[str, list[str]]:
        """``{"user/name": [symbols]}`` for every watchlist."""
        rows = self._send("GET", "/v1/watchlists", params={"user": user}).json()
        return {f"{w['user']}/{w['name']}": w["symbols"] for w in rows}

    def watchlist(self: Client, name: str, symbols: Iterable[str], description: str | None = None) -> dict:
        """Create or replace one of your watchlists."""
        return self._send(
            "PUT",
            f"/v1/watchlists/{name}",
            json=_compact({"symbols": list(symbols), "description": description}),
        ).json()

    def delete_watchlist(self: Client, name: str) -> None:
        self._send("DELETE", f"/v1/watchlists/{name}")

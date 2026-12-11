"""Journal helpers that need no server: flattening API rows and the stats table."""

import polars as pl

from prime_radiant.journal import journal_stats, plays_frame


def _row(id_, setup, status, pnl, r, user="murat"):
    return {
        "id": id_,
        "user": user,
        "symbol": "AAPL",
        "status": status,
        "setup": setup,
        "context": {"as_of": "2026-12-10"},
        "created_at": "2026-12-11T12:00:00Z",
        "closed_at": None if status != "closed" else "2026-12-11T20:00:00Z",
        "summary": {"position": 0.0, "realized_pnl": pnl, "r_multiple": r, "first_fill_at": None},
    }


def test_plays_frame_flattens_summary_and_parses_times():
    df = plays_frame([_row(1, "breakout", "closed", 100.0, 1.0), _row(2, "breakout", "open", 0.0, None)])
    assert "context" not in df.columns and "summary" not in df.columns
    assert {"realized_pnl", "r_multiple", "position"} <= set(df.columns)
    assert df["created_at"].dtype == pl.Datetime("us", "America/New_York")
    assert df["created_at"][0].hour == 7  # 12:00 UTC = 07:00 New York (EST)
    assert plays_frame([]).is_empty()


def test_journal_stats_closed_only_and_grouped():
    df = plays_frame(
        [
            _row(1, "breakout", "closed", 100.0, 1.0),
            _row(2, "breakout", "closed", -50.0, -0.5),
            _row(3, "pullback", "closed", 30.0, None),  # no stop: no R
            _row(4, "pullback", "open", 0.0, None),  # not closed: ignored
        ]
    )
    overall = journal_stats(df, by=None)
    assert overall["plays"][0] == 3
    assert overall["win_rate"][0] == round(2 / 3, 3)
    assert overall["pnl"][0] == 80.0
    by_setup = journal_stats(df).sort("setup")
    assert by_setup["setup"].to_list() == ["breakout", "pullback"]
    assert by_setup["avg_r"].to_list() == [0.25, None]
    assert by_setup["avg_loss"].to_list() == [-50.0, None]

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Prime Radiant: journal")


@app.cell
def _():
    import datetime as dt

    import marimo as mo
    import polars as pl

    import prime_radiant as pr

    return dt, mo, pl, pr


@app.cell
def _(mo, pr):
    me = pr.me()["user"]
    # Bumped after every save, so the tables below reload.
    get_version, set_version = mo.state(0)
    # The last fill/cancel confirmation, shown above the refreshed table.
    get_flash, set_flash = mo.state(None)
    mo.md(
        f"""
        # Journal

        Writing as **{me}**. Write the play down *before* the trade: the thesis, where it's
        wrong (stop), where you'd take profit, and the size. Once the first fill is in,
        the plan is frozen; what changes after that goes in a note.
        """
    )
    return get_flash, get_version, me, set_flash, set_version


@app.cell
def _(mo):
    mo.md("""
    ## New play
    """)


@app.cell
def _(mo, pr):
    universe = pr.symbols()["symbol"].to_list()
    new_form = mo.ui.batch(
        mo.md(
            """
            {symbol} {direction} {horizon} {account}

            {thesis}

            {entry} {stop} {target} {size}

            {setup} {tags} {conviction}
            """
        ),
        {
            "symbol": mo.ui.dropdown(
                universe, value="SPY", searchable=True, label="Symbol"
            ),
            "direction": mo.ui.radio(
                ["long", "short"], value="long", inline=True, label="Direction"
            ),
            "horizon": mo.ui.dropdown(
                ["intraday", "swing", "position"], value="swing", label="Horizon"
            ),
            "account": mo.ui.radio(
                ["paper", "live"], value="paper", inline=True, label="Account"
            ),
            "thesis": mo.ui.text_area(
                placeholder="Why this trade, and what would prove it wrong?",
                full_width=True,
                rows=3,
                label="Thesis",
            ),
            "entry": mo.ui.number(start=0, step=0.01, label="Entry"),
            "stop": mo.ui.number(start=0, step=0.01, label="Stop"),
            "target": mo.ui.number(start=0, step=0.01, label="Target"),
            "size": mo.ui.number(start=0, step=1, label="Shares"),
            "setup": mo.ui.text(placeholder="breakout", label="Setup"),
            "tags": mo.ui.text(placeholder="earnings, gap", label="Tags"),
            "conviction": mo.ui.slider(
                1, 5, value=3, show_value=True, label="Conviction"
            ),
        },
    ).form(submit_button_label="Save play", bordered=True)
    new_form
    return (new_form,)


@app.cell
def _(mo, new_form, pr, set_version):
    def _risk_line(p: dict) -> str:
        entry, stop, target, size = (
            p.get(k)
            for k in ("planned_entry", "planned_stop", "planned_target", "planned_size")
        )
        if not (entry and stop):
            return "No entry/stop: saved as an idea."
        risk = abs(entry - stop)
        parts = [f"risk {risk:.2f}/share"]
        if size:
            parts.append(f"**${risk * size:,.0f}** at stake")
        if target:
            parts.append(f"reward:risk **{abs(target - entry) / risk:.1f}**")
        return " · ".join(parts)

    def _context_line(c: dict | None) -> str:
        if not c:
            return "No market snapshot (no recent daily data)."
        s, m = c["symbol"], c.get("market") or {}

        def pct(x):
            return "n/a" if x is None else f"{x:+.1%}"

        trend = "above" if s["sma50"] and s["close"] > s["sma50"] else "below"
        return (
            f"As of {c['as_of']}: {s['symbol']} {s['close']:.2f}, 20d {pct(s['return_20d'])}, "
            f"{trend} its 50-day, ATR {s['atr14_pct'] or 0:.1%}, {pct(s['from_52w_high'])} from the 52w high. "
            + (
                f"SPY 20d {pct(m.get('return_20d'))}."
                if m and s["symbol"] != m.get("symbol")
                else ""
            )
        )

    saved = None
    if new_form.value:
        v = new_form.value
        try:
            saved = pr.new_play(
                v["symbol"],
                v["direction"],
                v["thesis"],
                entry=v["entry"] or None,
                stop=v["stop"] or None,
                target=v["target"] or None,
                size=v["size"] or None,
                setup=v["setup"].strip() or None,
                tags=[t for t in (x.strip() for x in v["tags"].split(",")) if t],
                conviction=v["conviction"],
                horizon=v["horizon"],
                account=v["account"],
            )
            set_version(lambda n: n + 1)
        except pr.PrimeRadiantError as e:
            saved = e
    if saved is None:
        _out = mo.md("")
    elif isinstance(saved, Exception):
        _out = mo.callout(mo.md(f"Not saved: {saved.message}"), kind="danger")
    else:
        _out = mo.callout(
            mo.md(
                f"Saved play **#{saved['id']}** ({saved['status']}): {_risk_line(saved)}.\n\n"
                f"{_context_line(saved['context'])}"
            ),
            kind="success",
        )
    _out


@app.cell
def _(mo):
    mo.md("""
    ## Your active plays

    Select one to record a fill, add a note, or cancel it.
    """)


@app.cell
def _(get_flash, get_version, me, mo, pl, pr):
    get_version()
    _cols = [
        "id", "symbol", "direction", "status", "setup", "planned_entry", "planned_stop",
        "planned_target", "planned_size", "position", "avg_entry", "realized_pnl", "created_at",
    ]  # fmt: skip
    _mine = pr.plays(user=me)
    _active = (
        _mine.filter(pl.col("status").is_in(["idea", "planned", "open"])).select(_cols)
        if not _mine.is_empty()
        else _mine
    )
    active = mo.ui.table(_active, selection="single", show_download=False, label="")
    mo.vstack(
        [
            get_flash() or "",
            active if not _active.is_empty() else mo.md("_Nothing active._"),
        ]
    )
    return (active,)


@app.cell
def _(active, mo):
    _sel = active.value
    selected_id = int(_sel["id"][0]) if _sel is not None and len(_sel) else None
    fill_form = mo.ui.batch(
        mo.md("{side} {quantity} {price} {fees} {note}"),
        {
            "side": mo.ui.radio(["buy", "sell"], value="buy", inline=True),
            "quantity": mo.ui.number(start=0, step=1, label="Shares"),
            "price": mo.ui.number(start=0, step=0.01, label="Price"),
            "fees": mo.ui.number(start=0, step=0.01, value=0, label="Fees"),
            "note": mo.ui.text(placeholder="optional", label="Note"),
        },
    ).form(submit_button_label="Record fill (now)", bordered=False)
    note_form = mo.ui.text_area(
        placeholder="What changed, and why?", rows=2, full_width=True
    ).form(submit_button_label="Add note", bordered=False)
    cancel = mo.ui.run_button(label="Cancel this play (not taken)", kind="warn")
    (
        mo.vstack(
            [
                mo.md(f"### Play #{selected_id}"),
                mo.md("**Fill**"),
                fill_form,
                mo.md("**Note**"),
                note_form,
                cancel,
            ]
        )
        if selected_id
        else None
    )
    return cancel, fill_form, note_form, selected_id


@app.cell
def _(cancel, fill_form, mo, note_form, pr, selected_id, set_flash, set_version):
    _msg = None
    try:
        if (
            selected_id
            and fill_form.value
            and fill_form.value["quantity"]
            and fill_form.value["price"]
        ):
            _v = fill_form.value
            _d = pr.fill(
                selected_id,
                _v["side"],
                _v["quantity"],
                _v["price"],
                fees=_v["fees"] or 0.0,
                note=_v["note"].strip() or None,
            )
            _s = _d["summary"]
            set_flash(
                mo.callout(
                    mo.md(
                        f"Recorded. Play #{selected_id} is **{_d['status']}**: position {_s['position']:g}, "
                        f"realized P&L {_s['realized_pnl']:,.2f}"
                        + (
                            f", **{_s['r_multiple']:+.2f}R**"
                            if _s["r_multiple"] is not None
                            else ""
                        )
                    ),
                    kind="success",
                )
            )
            set_version(lambda n: n + 1)
        elif selected_id and note_form.value:
            pr.note(selected_id, note_form.value)
            _msg = mo.callout("Note added.", kind="success")
        elif selected_id and cancel.value:
            pr.cancel_play(selected_id)
            set_flash(mo.callout(f"Play #{selected_id} cancelled.", kind="warn"))
            set_version(lambda n: n + 1)
    except pr.PrimeRadiantError as e:
        _msg = mo.callout(mo.md(f"Refused: {e.message}"), kind="danger")
    _msg


@app.cell
def _(mo):
    mo.md("""
    ## All plays
    """)


@app.cell
def _(get_version, mo, pr):
    get_version()
    _status = mo.ui.multiselect(
        ["idea", "planned", "open", "closed", "cancelled"], label="Status"
    )
    all_plays = pr.plays()
    status_filter = _status
    _status
    return all_plays, status_filter


@app.cell
def _(all_plays, mo, pl, status_filter):
    _df = all_plays
    if not _df.is_empty() and status_filter.value:
        _df = _df.filter(pl.col("status").is_in(status_filter.value))
    _cols = [
        "id", "user", "symbol", "direction", "status", "account", "setup", "conviction",
        "avg_entry", "avg_exit", "realized_pnl", "r_multiple", "opened_at", "closed_at", "thesis",
    ]  # fmt: skip
    browse = mo.ui.table(
        _df.select([c for c in _cols if c in _df.columns])
        if not _df.is_empty()
        else _df,
        selection="single",
        show_download=False,
        wrapped_columns=["thesis"],
    )
    browse if not _df.is_empty() else mo.md("_No plays yet._")
    return (browse,)


@app.cell
def _(browse, dt, mo, pl, pr):
    from zoneinfo import ZoneInfo

    _sel = browse.value
    play = pr.play(int(_sel["id"][0])) if _sel is not None and len(_sel) else None
    mo.stop(
        play is None,
        mo.md("_Select a play to see its chart, fills, notes and reviews._"),
    )

    _NY = ZoneInfo("America/New_York")
    # Raw prices: the plan and the fills are as traded.
    _created = dt.datetime.fromisoformat(play["created_at"])
    _last = play["closed_at"] or play["opened_at"]
    _end = dt.datetime.fromisoformat(_last).date() if _last else dt.date.today()
    _end = max(_end + dt.timedelta(days=20), _created.date())
    _bars = pr.bars(
        play["symbol"],
        _created.date() - dt.timedelta(days=120),
        min(_end, dt.date.today()),
        adjust="none",
    )

    _levels = {
        name: pl.Series([play[f"planned_{key}"]] * _bars.height, dtype=pl.Float64)
        for name, key in (("Entry", "entry"), ("Stop", "stop"), ("Target", "target"))
        if play[f"planned_{key}"]
    }
    _marks = [
        {
            # Daily chart: mark the fill's trading day (New York date).
            "time": dt.datetime.fromisoformat(e["executed_at"]).astimezone(_NY).date(),
            "position": "belowBar" if e["side"] == "buy" else "aboveBar",
            "shape": "arrowUp" if e["side"] == "buy" else "arrowDown",
            "color": "#2563eb" if e["side"] == "buy" else "#ea580c",
            "text": f"{e['side']} {e['quantity']:g} @ {e['price']:g}",
        }
        for e in play["executions"]
    ]
    _marks.append(
        {
            "time": _created.date(),
            "position": "aboveBar",
            "shape": "circle",
            "color": "#6b7280",
            "text": "written",
        }
    )
    _s = play["summary"]
    _r = f"{_s['r_multiple']:+.2f}R" if _s["r_multiple"] is not None else "n/a"
    _pos = (
        f"Holding **{_s['position']:g}** at {_s['avg_entry']:.2f}. "
        if _s["position"]
        else ""
    )
    mo.vstack(
        [
            mo.md(
                f"### #{play['id']} {play['symbol']} {play['direction']} · {play['status']} · by {play['user']}\n\n"
                f"> {play['thesis']}\n\n"
                f"Setup **{play['setup'] or '-'}**, conviction {play['conviction'] or '-'}, "
                f"tags {', '.join(play['tags']) or '-'}. {_pos}Realized P&L **{_s['realized_pnl']:,.2f}** ({_r})."
            ),
            mo.ui.anywidget(
                pr.chart(
                    _bars,
                    f"{play['symbol']} daily, raw",
                    overlays=_levels,
                    markers=_marks,
                    height=380,
                )
            ),
        ]
    )
    return (play,)


@app.cell
def _(mo, pl, play):
    _fills = pl.DataFrame(play["executions"]) if play["executions"] else None
    _notes = (
        "\n".join(
            f"- **{n['user']}** ({n['created_at'][:16]}): {n['body']}"
            for n in play["notes"]
        )
        or "_none_"
    )
    _reviews = (
        "\n".join(
            f"- **{r['user']}**: {r['lesson']} (grade {r['grade'] or '-'}, followed plan: "
            f"{r['followed_plan']}, mistakes: {', '.join(r['mistakes']) or '-'})"
            for r in play["reviews"]
        )
        or "_none_"
    )
    mo.vstack(
        [
            mo.md("**Fills**"),
            mo.ui.table(_fills.drop("play_id"), selection=None, show_download=False)
            if _fills is not None
            else mo.md("_none_"),
            mo.md(f"**Notes**\n\n{_notes}\n\n**Reviews**\n\n{_reviews}"),
        ]
    )


@app.cell
def _(mo, play):
    review_form = mo.ui.batch(
        mo.md("{lesson}\n\n{followed_plan} {grade} {mistakes}"),
        {
            "lesson": mo.ui.text_area(
                placeholder="The one lesson", rows=2, full_width=True, label="Lesson"
            ),
            "followed_plan": mo.ui.radio(
                ["yes", "no"], value="yes", inline=True, label="Followed the plan?"
            ),
            "grade": mo.ui.slider(
                1, 5, value=3, show_value=True, label="Decision grade"
            ),
            "mistakes": mo.ui.text(placeholder="chased, moved-stop", label="Mistakes"),
        },
    ).form(submit_button_label=f"Review #{play['id']}", bordered=True)
    review_form
    return (review_form,)


@app.cell
def _(mo, play, pr, review_form, set_version):
    _msg = None
    if review_form.value:
        _v = review_form.value
        try:
            pr.review(
                play["id"],
                _v["lesson"],
                followed_plan=_v["followed_plan"] == "yes",
                grade=_v["grade"],
                mistakes=[
                    m for m in (x.strip() for x in _v["mistakes"].split(",")) if m
                ],
            )
            set_version(lambda n: n + 1)
            _msg = mo.callout("Review saved.", kind="success")
        except pr.PrimeRadiantError as e:
            _msg = mo.callout(mo.md(f"Refused: {e.message}"), kind="danger")
    _msg


@app.cell
def _(mo):
    mo.md("""
    ## How are we doing?

    Closed plays only. R = realized P&L ÷ what the stop put at risk; plays without a stop
    have no R. A small sample says little: look at it, don't trust it yet.
    """)


@app.cell
def _(mo):
    group_by = mo.ui.dropdown(
        ["setup", "user", "direction", "account", "horizon", "conviction"],
        value="setup",
        label="Group by",
    )
    group_by
    return (group_by,)


@app.cell
def _(all_plays, group_by, mo, pr):
    mo.stop(
        all_plays.is_empty() or "closed" not in all_plays["status"].to_list(),
        mo.md("_No closed plays yet._"),
    )
    mo.vstack(
        [
            mo.md("**Overall**"),
            pr.journal_stats(all_plays, by=None),
            mo.md(f"**By {group_by.value}**"),
            pr.journal_stats(all_plays, by=group_by.value),
        ]
    )


@app.cell
def _(mo):
    mo.md("""
    ## This week's plan
    """)


@app.cell
def _(dt, get_version, me, mo, pr):
    get_version()
    _monday = dt.date.today() - dt.timedelta(days=dt.date.today().weekday())
    _plans = pr.plans(period="week", start=_monday, end=_monday)
    _mine = (
        _plans.filter(_plans["user"] == me)["body"].to_list()
        if not _plans.is_empty()
        else []
    )
    plan_form = mo.ui.text_area(
        value=_mine[0] if _mine else "",
        placeholder="Market view, focus list, rules for the week (max trades, max loss, ...)",
        rows=5,
        full_width=True,
    ).form(submit_button_label="Save week plan", bordered=True)
    _others = (
        "\n\n".join(
            f"**{r['user']}**: {r['body']}"
            for r in _plans.iter_rows(named=True)
            if r["user"] != me
        )
        if not _plans.is_empty()
        else ""
    )
    mo.vstack([mo.md(f"Week of {_monday:%d %b %Y}"), plan_form, mo.md(_others)])
    return (plan_form,)


@app.cell
def _(mo, plan_form, pr, set_version):
    _msg = None
    if plan_form.value:
        pr.plan("week", plan_form.value)
        set_version(lambda n: n + 1)
        _msg = mo.callout("Plan saved.", kind="success")
    _msg


if __name__ == "__main__":
    app.run()

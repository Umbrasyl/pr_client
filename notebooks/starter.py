import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium", app_title="Prime Radiant: starter")


@app.cell
def _():
    import marimo as mo
    import plotly.express as px
    import polars as pl

    import prime_radiant as pr

    return mo, pl, pr, px


@app.cell
def _(mo, pr):
    who = pr.me()
    mo.md(
        f"""
        # Prime Radiant research workbench

        Connected as **{who["user"]}** ({who["role"]}). Market data here is licensed for
        personal use: keep raw bars in this workbench, never share or export them.
        """
    )


@app.cell
def _(mo, pr):
    universe = pr.symbols()
    symbol = mo.ui.dropdown(universe["symbol"].to_list(), value="AAPL", label="Symbol")
    freq = mo.ui.dropdown(["1min", "5min", "15min", "30min", "1h", "1d"], value="5min", label="Freq")
    start = mo.ui.date(value="2026-11-02", label="From")
    end = mo.ui.date(value="2026-11-13", label="To")
    adjust = mo.ui.radio(["splits", "all", "none"], value="splits", label="Adjust", inline=True)
    session = mo.ui.radio(["regular", "extended"], value="regular", label="Session", inline=True)
    mo.hstack([symbol, freq, start, end, adjust, session], wrap=True)
    return adjust, end, freq, session, start, symbol


@app.cell
def _(adjust, end, freq, pr, session, start, symbol):
    bars = pr.bars(
        symbol.value,
        start.value,
        end.value,
        freq=freq.value,
        adjust=adjust.value,
        session=session.value,
    )
    bars
    return (bars,)


@app.cell
def _(bars, freq, mo, pr, symbol):
    sma = bars["close"].rolling_mean(20)
    mo.ui.anywidget(
        pr.chart(
            bars,
            f"{symbol.value} · {freq.value}",
            overlays={"SMA 20": sma},
        )
    )


@app.cell
def _(mo):
    mo.md("""
    ## Why adjustment matters: AAPL around its 4-for-1 split (31 Aug 2020)

    Raw prices drop 75% overnight; split-adjusted prices are continuous.
    """)


@app.cell
def _(mo, pl, pr):
    raw = pr.bars("AAPL", "2020-07", "2020-10", adjust="none").with_columns(pl.lit("raw").alias("prices"))
    adj = pr.bars("AAPL", "2020-07", "2020-10", adjust="splits").with_columns(pl.lit("split-adjusted").alias("prices"))
    mo.hstack(
        [
            mo.ui.anywidget(pr.chart(raw.drop("prices"), "AAPL raw", height=300)),
            mo.ui.anywidget(pr.chart(adj.drop("prices"), "AAPL split-adjusted", height=300)),
        ],
        widths="equal",
    )


@app.cell
def _(mo):
    mo.md("""
    ## A first statistic: daily return distributions (total return, 2016–today)
    """)


@app.cell
def _(mo, pl, pr, px):
    daily = pr.bars(["SPY", "AAPL", "TLT", "GLD"], 2016, adjust="all")
    returns = daily.with_columns(
        (pl.col("close") / pl.col("close").shift(1).over("symbol") - 1).alias("ret")
    ).drop_nulls("ret")
    stats = (
        returns.group_by("symbol")
        .agg(
            (pl.col("ret").mean() * 252).alias("ann_return"),
            (pl.col("ret").std() * 252**0.5).alias("ann_vol"),
            pl.col("ret").skew().alias("skew"),
            pl.col("ret").kurtosis().alias("excess_kurtosis"),
        )
        .with_columns((pl.col("ann_return") / pl.col("ann_vol")).alias("sharpe_0rf"))
        .sort("symbol")
    )
    fig = px.histogram(
        returns.filter(pl.col("ret").abs() < 0.1), x="ret", color="symbol",
        barmode="overlay", nbins=200, opacity=0.5, title="Daily returns",
    )
    mo.vstack([stats, fig])


if __name__ == "__main__":
    app.run()

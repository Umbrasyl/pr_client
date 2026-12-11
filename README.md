# prime_radiant: research client

Market data and the journal from the Prime Radiant API as polars DataFrames, for
code-based research (and, later, the Phase 4 backtester).

> **For charts, the journal, stats and plans, use the web app** at `/app` on the backend
> (`https://<mac>.<tailnet>.ts.net/app/`; see `backend/web/README.md`). Since 11 Dec 2026
> it is the main frontend. The marimo notebooks and the Lightweight Charts widget in this
> repo are **shelved**: kept and working, but no longer developed.

> **Licence:** vendor data is for personal use by the two researchers only. Keep raw bars
> in your own workbench: don't share notebooks with data in them, and don't export bars
> anywhere others can read them.

## Setup (once)

1. Install [uv](https://docs.astral.sh/uv/).
2. Get an API key from whoever runs the backend (`docker compose exec api pr-api key create <you>`)
   and save it privately:

   ```bash
   mkdir -p ~/.config/prime_radiant && chmod 700 ~/.config/prime_radiant
   ```

   Then create `~/.config/prime_radiant/config.toml` with `chmod 600` permissions, containing:

   ```toml
   url = "http://127.0.0.1:8080"   # or the server's Tailscale address
   key = "pr_..."
   ```

   (`PR_API_URL` / `PR_API_KEY` environment variables also work.)
3. Install:

   ```bash
   uv sync --extra research                    # the package + analysis libraries
   uv sync --extra notebook --extra research   # also marimo, for the shelved notebooks
   ```

## Use

```python
import prime_radiant as pr

pr.me()                                          # who am I
pr.symbols()                                     # the universe, incl. delisted names
df = pr.bars("AAPL", "2020", "2024", freq="5min")   # split-adjusted, New York time
pr.bars(["SPY", "TLT"], 2016, adjust="all")      # daily total return, long format
pr.corporate_actions("GE")                       # splits, spinoffs, dividends
```

| Argument | Values |
|---|---|
| `start`, `end` | `2020`, `"2020-03"`, `"2020-03-15"` or a date; inclusive; `end` defaults to today |
| `freq` | `1min` `5min` `15min` `30min` `1h` (from 1-min bars, 2016+), `1d` (daily, 1990+) |
| `adjust` | `splits` (default: splits + spinoffs), `all` (+ dividends = total return), `none` (raw) |
| `session` | `regular` (09:30–16:00, closing auction in the last bar), `extended` (04:00–20:00) |
| `tz` | intraday `ts` time zone; default `America/New_York`, `None` = UTC |

### Journal

The same journal as the web app, from code (handy for analysis and bulk work):

```python
p = pr.new_play("AAPL", "long", "Reclaimed the 50-day; buy the retest.",
                entry=230, stop=224, target=245, size=50, setup="reclaim", conviction=3)
pr.fill(p["id"], "buy", 50, 230.4)          # first fill: the play is open, its plan frozen
pr.note(p["id"], "Raised stop to 228 after the gap up.")
pr.fill(p["id"], "sell", 50, 241.0)         # flat again: closed, with P&L and R
pr.review(p["id"], "Took profit early; fine.", followed_plan=True, grade=4)

pr.plays(status="closed")                    # one row per play, summary as columns
pr.journal_stats(pr.plays(), by="setup")     # win rate, average R, P&L per setup
pr.play(p["id"])                             # everything, incl. the market snapshot
pr.plan("week", "Max 2 new trades; no earnings plays.")
pr.watchlist("swing", ["AAPL", "MSFT", "NVDA"])
```

Prices in the journal are as traded (raw). Both of us see every play; only the author
changes a play or its fills. `pr.delete_play` removes a play that never had fills.

## Develop

```bash
uv run pytest     # unit tests; API tests run too when the backend is reachable
```

## Shelved: notebooks and the chart widget

Still in the repo and working, not developed further (the web app replaced them):

```bash
uv run marimo edit notebooks/starter.py    # charts and return statistics
uv run marimo edit notebooks/journal.py    # the journal as a notebook
```

`pr.chart(df, "AAPL", overlays={...})` draws candles in marimo (`mo.ui.anywidget(...)`),
Jupyter and VS Code. It is `src/prime_radiant/chart.py` + `static/chart.js` on TradingView
Lightweight Charts v5.3.0 (vendored, Apache 2.0; see `static/NOTICE.md`); the TradingView
attribution logo must stay visible.

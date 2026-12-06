# prime_radiant: research client

Market data from the Prime Radiant API as polars DataFrames, and candlestick charts that
work in marimo, Jupyter and VS Code.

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
3. Install everything for the workbench:

   ```bash
   uv sync --extra notebook --extra research
   ```

## Use

```bash
uv run marimo edit notebooks/starter.py    # the starter notebook
```

```python
import prime_radiant as pr

pr.me()                                          # who am I
pr.symbols()                                     # the universe, incl. delisted names
df = pr.bars("AAPL", "2020", "2024", freq="5min")   # split-adjusted, New York time
pr.bars(["SPY", "TLT"], 2016, adjust="all")      # daily total return, long format
pr.corporate_actions("GE")                       # splits, spinoffs, dividends
pr.chart(df, "AAPL", overlays={"SMA 20": df["close"].rolling_mean(20)})
```

| Argument | Values |
|---|---|
| `start`, `end` | `2020`, `"2020-03"`, `"2020-03-15"` or a date; inclusive; `end` defaults to today |
| `freq` | `1min` `5min` `15min` `30min` `1h` (from 1-min bars, 2016+), `1d` (daily, 1990+) |
| `adjust` | `splits` (default: splits + spinoffs), `all` (+ dividends = total return), `none` (raw) |
| `session` | `regular` (09:30–16:00, closing auction in the last bar), `extended` (04:00–20:00) |
| `tz` | intraday `ts` time zone; default `America/New_York`, `None` = UTC |

In marimo, wrap charts as `mo.ui.anywidget(pr.chart(df))`. In Jupyter, just display them.

## Develop

```bash
uv run pytest     # unit tests; API tests run too when the backend is reachable
```

The chart is `src/prime_radiant/chart.py` + `static/chart.js` on TradingView Lightweight
Charts v5.3.0 (vendored, Apache 2.0; see `static/NOTICE.md`). The TradingView attribution
logo must stay visible.

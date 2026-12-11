"""HTTP client for the Prime Radiant API. Bars arrive as Arrow and become polars DataFrames."""

from __future__ import annotations

import datetime as dt
import io
from collections.abc import Iterable
from typing import Literal

import httpx
import polars as pl

from . import config
from .journal import JournalMixin

Freq = Literal["1min", "5min", "15min", "30min", "1h", "1d"]
Adjust = Literal["none", "splits", "all"]
Session = Literal["regular", "extended"]
DateLike = str | int | dt.date

MARKET_TZ = "America/New_York"


class PrimeRadiantError(RuntimeError):
    """The API refused or failed a request; the message is the server's explanation."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(f"{status} {code}: {message}")
        self.status, self.code, self.message = status, code, message


def _date(d: DateLike | None) -> str | None:
    if d is None:
        return None
    if isinstance(d, dt.datetime):
        return d.date().isoformat()
    if isinstance(d, dt.date):
        return d.isoformat()
    return str(d)


class Client(JournalMixin):
    """One connection to the API. Most people use the module-level functions instead
    (``pr.bars(...)``), which share a default client built from the config."""

    def __init__(self, url: str | None = None, key: str | None = None, timeout: float = 120.0):
        self.settings = config.load(url, key)
        if not self.settings.key:
            raise PrimeRadiantError(
                0,
                "no_key",
                f"no API key: set PR_API_KEY or put `key = \"pr_...\"` in {config.CONFIG_PATH}",
            )
        self._http = httpx.Client(
            base_url=self.settings.url,
            headers={"Authorization": f"Bearer {self.settings.key}", "User-Agent": "prime-radiant-python"},
            timeout=timeout,
        )

    def __repr__(self) -> str:
        return f"Client({self.settings!r})"

    def _request(self, method: str, path: str, params: dict | None = None, json: dict | None = None) -> httpx.Response:
        params = {k: v for k, v in (params or {}).items() if v is not None}
        try:
            r = self._http.request(method, path, params=params, json=json)
        except httpx.ConnectError as e:
            raise PrimeRadiantError(0, "unreachable", f"cannot reach {self.settings.url}: is the backend running?") from e
        if r.is_success:
            return r
        try:
            err = r.json()["error"]
            raise PrimeRadiantError(r.status_code, err.get("code", "?"), err.get("message", r.text))
        except (ValueError, KeyError):
            raise PrimeRadiantError(r.status_code, "http_error", r.text[:300]) from None

    def _get(self, path: str, params: dict) -> httpx.Response:
        return self._request("GET", path, params=params)

    # -- metadata --------------------------------------------------------------------

    def me(self) -> dict:
        """Who this key belongs to, and its role."""
        return self._get("/v1/me", {}).json()

    def symbols(self, prefix: str | None = None) -> pl.DataFrame:
        """All instruments (incl. delisted) with their current or last ticker."""
        rows = self._get("/v1/symbols", {"prefix": prefix}).json()
        return pl.DataFrame(rows, infer_schema_length=None).with_columns(
            pl.col("first_traded_on", "last_traded_on").str.to_date()
        )

    def corporate_actions(self, symbol: str) -> pl.DataFrame:
        """Splits, spinoffs and dividends for one symbol (raw, as stored)."""
        rows = self._get("/v1/corporate-actions", {"symbol": symbol}).json()
        if not rows:
            return pl.DataFrame()
        return pl.DataFrame(rows, infer_schema_length=None).with_columns(pl.col("ex_date").str.to_date())

    # -- bars ------------------------------------------------------------------------

    def bars(
        self,
        symbol: str | Iterable[str],
        start: DateLike,
        end: DateLike | None = None,
        freq: Freq = "1d",
        adjust: Adjust = "splits",
        session: Session = "regular",
        tz: str | None = MARKET_TZ,
    ) -> pl.DataFrame:
        """OHLCV bars.

        - ``start`` / ``end``: ``2020``, ``"2020-03"``, ``"2020-03-15"`` or a date; inclusive.
          ``end`` defaults to today.
        - ``freq``: ``1min`` ``5min`` ``15min`` ``30min`` ``1h`` (from 1-min bars, 2016+) or
          ``1d`` (daily, 1990+).
        - ``adjust``: ``splits`` (default: splits and spinoffs), ``all`` (also dividends:
          total return) or ``none`` (raw prices as traded).
        - ``session``: ``regular`` (09:30–16:00; the closing auction is in the last bar)
          or ``extended`` (04:00–20:00). Intraday only.
        - ``tz``: intraday ``ts`` is converted to this zone (default New York); ``None`` keeps UTC.

        Several symbols return one long frame with a ``symbol`` column.
        """
        if not isinstance(symbol, str):
            frames = [
                self.bars(s, start, end, freq, adjust, session, tz).insert_column(0, pl.lit(s.upper()).alias("symbol"))
                for s in symbol
            ]
            return pl.concat(frames) if frames else pl.DataFrame()

        r = self._get(
            "/v1/bars",
            {
                "symbol": symbol,
                "start": _date(start),
                "end": _date(end),
                "freq": freq,
                "adjust": adjust,
                "session": session,
                "format": "arrow",
            },
        )
        df = pl.read_ipc_stream(io.BytesIO(r.content))
        if "ts" in df.columns and tz:
            df = df.with_columns(pl.col("ts").dt.convert_time_zone(tz))
        return df


_default: Client | None = None


def default_client() -> Client:
    global _default
    if _default is None:
        _default = Client()
    return _default


def connect(url: str | None = None, key: str | None = None) -> Client:
    """Replace the default client (e.g. to point at the server over Tailscale)."""
    global _default
    _default = Client(url, key)
    return _default

"""Where the data comes from.

Each kind of data sits behind a small interface, so a source can be replaced
without touching the code that builds snapshots. The first implementations
are free and need no API key: Yahoo Finance (through yfinance) for prices,
fundamentals and headlines, and FRED's public CSV endpoint for macro series.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from typing import Protocol

import httpx
import pandas as pd

from data.models import Fundamentals, NewsItem

log = logging.getLogger(__name__)

# yfinance reports failures on its own logger as well as by returning nothing.
# Failures are turned into snapshot issues here, so its log lines are noise.
# What it gave as its reason for a name is read from where it keeps it, and
# said in one line of our own (see YFinanceProvider.daily_bars).
logging.getLogger("yfinance").setLevel(logging.CRITICAL)

BAR_COLUMNS = ["open", "high", "low", "close", "adj_close", "volume", "dividends", "splits"]

# A request for many names comes back with what the source managed to get and
# nothing for the rest. The names left out are asked for again this many times,
# one after another, each time after a longer wait. More names than
# BARS_ONE_BY_ONE left out is not a patchy answer but a source that hardly
# answered (the line is down, say): those are asked for again all at once, so
# that a dead line costs seconds and not a wait on each name in turn.
BARS_ASKED_AGAIN = 2
BARS_WAIT_SECONDS = 2.0
BARS_ONE_BY_ONE = 25


class DataError(RuntimeError):
    """A data source failed or returned something unusable."""


# ── Interfaces ───────────────────────────────────────────────────────────────

class MarketDataProvider(Protocol):
    def daily_bars(self, symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
        """Daily bars per symbol from `start` to `end` inclusive.

        Each frame is indexed by session date, oldest first, with BAR_COLUMNS.
        Open, high, low and close are adjusted for splits but not for
        dividends; `adj_close` is adjusted for both. Symbols with no data are
        left out of the result.
        """

    def fundamentals(self, symbol: str) -> Fundamentals: ...

    def next_earnings(self, symbol: str, after: date) -> date | None: ...


class NewsProvider(Protocol):
    def headlines(self, symbol: str, limit: int) -> list[NewsItem]: ...


class MacroProvider(Protocol):
    def series(self, series_id: str, start: date) -> list[tuple[date, float]]:
        """Observations of one series from `start`, oldest first, missing values dropped."""


# ── Yahoo Finance ────────────────────────────────────────────────────────────

_YF_COLUMNS = {
    "Open": "open", "High": "high", "Low": "low", "Close": "close", "Adj Close": "adj_close",
    "Volume": "volume", "Dividends": "dividends", "Stock Splits": "splits",
}


def normalize_download(frame: pd.DataFrame | None, symbols: list[str]) -> dict[str, pd.DataFrame]:
    """Turn the frame yfinance returns for several symbols into one tidy frame each."""
    result: dict[str, pd.DataFrame] = {}
    if frame is None or frame.empty:
        return result
    grouped = isinstance(frame.columns, pd.MultiIndex)
    for symbol in symbols:
        if grouped:
            if symbol not in frame.columns.get_level_values(0):
                continue
            part = frame[symbol]
        else:
            part = frame
        part = part.rename(columns=_YF_COLUMNS).copy()
        if "close" not in part.columns:
            continue
        if "adj_close" not in part.columns:
            part["adj_close"] = part["close"]
        for column in ("open", "high", "low", "volume"):
            if column not in part.columns:
                part[column] = float("nan")
        for column in ("dividends", "splits"):
            if column not in part.columns:
                part[column] = 0.0
            part[column] = part[column].fillna(0.0)
        part = part[BAR_COLUMNS].dropna(subset=["close"])
        if part.empty:
            continue
        # The index holds each session's date in the exchange's own time zone.
        # Taking .date() directly keeps that date; converting zones could shift it.
        part.index = [stamp.date() for stamp in pd.DatetimeIndex(part.index)]
        # The source occasionally repeats a session. A repeated row would be
        # counted as an extra day by every windowed indicator.
        part = part[~part.index.duplicated(keep="last")]
        result[symbol] = part.sort_index()
    return result


def _with_reasons(names: list[str], why: dict[str, str]) -> str:
    """The names with the reason given for each, names that share a reason named together.

    A reason is the library's own text, so it is put on one line and cut to a length a log can hold.
    """
    by_reason: dict[str, list[str]] = {}
    for name in sorted(names):
        reason = " ".join(why.get(name.upper(), "no reason given").split())[:200]
        by_reason.setdefault(reason, []).append(name)
    return "; ".join(f"{', '.join(group)}: {reason}" for reason, group in by_reason.items())


class YFinanceProvider:
    """Prices, fundamentals, earnings dates and headlines from Yahoo Finance.

    yfinance is an unofficial client. It is good enough for paper trading and
    research, and should be replaced by a contracted source before real money
    depends on it.
    """

    def __init__(self, sleep: Callable[[float], None] = time.sleep) -> None:
        self._sleep = sleep

    def daily_bars(self, symbols: list[str], start: date, end: date) -> dict[str, pd.DataFrame]:
        """Daily bars per symbol, the symbols the source has nothing on left out.

        One request for all of them at once. The source answers such a
        request with what it managed to get and is silent on the rest: twice
        in November 2026 that was a different quarter of seventy names, each
        with years of history. So the names left out are asked for again,
        one after another (all at once where there are many), before they
        are taken to have no data; and what happened is said in one line of
        the log, with the library's reason.
        """
        if not symbols:
            return {}
        bars, why = self._download(symbols, start, end, threads=True)
        left = [symbol for symbol in symbols if symbol not in bars]
        if left:
            first, at_first, requests = len(left), _with_reasons(left, why), 1
            for turn in range(1, BARS_ASKED_AGAIN + 1):
                self._sleep(BARS_WAIT_SECONDS * turn)
                requests += 1
                try:
                    more, why = self._download(left, start, end, threads=len(left) > BARS_ONE_BY_ONE)
                except DataError as e:
                    more, why = {}, {symbol.upper(): str(e) for symbol in left}
                bars.update(more)
                left = [symbol for symbol in left if symbol not in bars]
                if not left:
                    break
            outcome = (f"still none after {requests} request(s) for {_with_reasons(left, why)}" if left
                       else f"all came back, after {requests} request(s)")
            log.warning("Price source: no daily bars for %d of %d name(s) at the first request (%s). Asked again: %s.",
                        first, len(symbols), at_first, outcome)
        return {symbol: bars[symbol][(bars[symbol].index >= start) & (bars[symbol].index <= end)]
                for symbol in symbols if symbol in bars}

    def _download(
        self, symbols: list[str], start: date, end: date, *, threads: bool,
    ) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
        """One request: the bars of the names it brought, and the library's reason for each name it did not."""
        import yfinance as yf

        try:
            frame = yf.download(
                symbols, start=start, end=end + timedelta(days=1), auto_adjust=False, actions=True,
                group_by="ticker", progress=False, threads=threads,
            )
        except Exception as e:
            raise DataError(f"Yahoo Finance price download failed: {e}") from e
        # Where the library keeps why a name failed, under the symbol in capitals. It promises no such
        # thing: where it is not there, the names are asked for again all the same and no reason is given.
        said = getattr(getattr(yf, "shared", None), "_ERRORS", None)
        reasons = {str(symbol).upper(): str(reason) for symbol, reason in said.items()} if isinstance(said, dict) else {}
        return normalize_download(frame, symbols), reasons

    def fundamentals(self, symbol: str) -> Fundamentals:
        import yfinance as yf

        try:
            info = yf.Ticker(symbol).info or {}
        except Exception as e:
            raise DataError(f"Yahoo Finance fundamentals failed for {symbol}: {e}") from e
        if not info.get("quoteType"):
            raise DataError(f"Yahoo Finance returned no fundamentals for {symbol}.")
        return Fundamentals(
            name=info.get("shortName") or info.get("longName") or "",
            quote_type=info.get("quoteType") or "",
            sector=info.get("sector") or "",
            industry=info.get("industry") or "",
            market_cap=info.get("marketCap"),
            trailing_pe=info.get("trailingPE"),
            forward_pe=info.get("forwardPE"),
            eps_ttm=info.get("trailingEps"),
            profit_margin=info.get("profitMargins"),
            revenue_growth=info.get("revenueGrowth"),
            earnings_growth=info.get("earningsGrowth"),
            beta=info.get("beta"),
            dividend_yield=info.get("dividendYield"),
        )

    def next_earnings(self, symbol: str, after: date) -> date | None:
        import yfinance as yf

        try:
            calendar = yf.Ticker(symbol).calendar or {}
        except Exception as e:
            raise DataError(f"Yahoo Finance calendar failed for {symbol}: {e}") from e
        upcoming = [
            day for day in (calendar.get("Earnings Date") or [])
            if isinstance(day, date) and day > after
        ]
        return min(upcoming) if upcoming else None

    def earnings_reports(self, symbol: str) -> list[datetime]:
        """When the company reported its results, oldest first, as New York times.

        The source lists the next report or two as well: dates after the
        caller's own cut-off are the caller's to drop. A time of midnight
        means the source gives the day and not the hour. This goes through
        the source's earnings calendar page, which the client can only read
        with the lxml package installed.
        """
        import yfinance as yf

        try:
            frame = yf.Ticker(symbol).get_earnings_dates(limit=100)
        except ImportError as e:
            raise DataError(f"Yahoo Finance earnings dates need a package that is not installed: {e}") from e
        except Exception as e:
            raise DataError(f"Yahoo Finance earnings dates failed for {symbol}: {e}") from e
        if frame is None:
            return []
        stamps = pd.DatetimeIndex(frame.index)
        if stamps.tz is None:
            stamps = stamps.tz_localize("America/New_York")
        return sorted(stamp.tz_convert("America/New_York").to_pydatetime() for stamp in stamps)

    def headlines(self, symbol: str, limit: int) -> list[NewsItem]:
        import yfinance as yf

        try:
            found = yf.Search(symbol, news_count=limit * 3).news or []
        except Exception as e:
            raise DataError(f"Yahoo Finance news search failed for {symbol}: {e}") from e
        items = []
        for entry in found:
            related = entry.get("relatedTickers")
            if related is not None and symbol not in related:
                continue  # the search also returns general market stories
            title = (entry.get("title") or "").strip()
            if not title:
                continue
            stamp = entry.get("providerPublishTime")
            items.append(NewsItem(
                title=title,
                publisher=entry.get("publisher") or "",
                published=datetime.fromtimestamp(stamp, tz=timezone.utc) if stamp else None,
                link=entry.get("link") or "",
            ))
        return items[:limit]


# ── FRED ─────────────────────────────────────────────────────────────────────

class FredProvider:
    """Macro series from FRED's public CSV download. No API key is needed."""

    URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._http = client or httpx.Client(timeout=30, follow_redirects=True)

    def series(self, series_id: str, start: date) -> list[tuple[date, float]]:
        try:
            response = self._http.get(self.URL, params={"id": series_id, "cosd": start.isoformat()})
        except httpx.HTTPError as e:
            raise DataError(f"FRED request failed for {series_id}: {e}") from e
        if response.status_code != 200:
            raise DataError(f"FRED returned {response.status_code} for {series_id}.")
        lines = response.text.strip().splitlines()
        if not lines or "," not in lines[0] or series_id not in lines[0]:
            raise DataError(f"FRED did not return a CSV for {series_id}.")
        observations = []
        for line in lines[1:]:
            day, _, value = line.partition(",")
            try:
                observations.append((date.fromisoformat(day.strip()), float(value)))
            except ValueError:
                continue  # FRED writes "." on days with no observation
        if not observations:
            raise DataError(f"FRED returned no observations for {series_id}.")
        return observations

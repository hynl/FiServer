"""Market data fetching: price, volume, OHLCV candles."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

import pandas as pd


Symbol = str  # e.g. "ETHUSDT"
Interval = Literal["1m", "5m", "15m", "1h", "4h", "1d"]


async def fetch_price(symbol: Symbol = "ETHUSDT") -> float:
    """Return the latest spot price for the given symbol.

    TODO: implement with Binance REST API or CoinGecko.
    """
    raise NotImplementedError


async def fetch_volume(
    symbol: Symbol = "ETHUSDT",
    interval: Interval = "1h",
    limit: int = 100,
) -> pd.DataFrame:
    """Return a DataFrame of trading volume candles.

    Columns: open_time, close_time, volume, quote_volume, taker_buy_volume

    TODO: implement with Binance klines endpoint.
    """
    raise NotImplementedError


async def fetch_ohlcv(
    symbol: Symbol = "ETHUSDT",
    interval: Interval = "1h",
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 500,
) -> pd.DataFrame:
    """Return a DataFrame of OHLCV candlestick data.

    Columns: open_time, open, high, low, close, volume, close_time

    TODO: implement with Binance klines endpoint.
    """
    raise NotImplementedError

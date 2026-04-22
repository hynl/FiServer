"""Data fetching utilities — market data, news, on-chain data."""

from fiserver.core.data.market import fetch_ohlcv, fetch_price, fetch_volume
from fiserver.core.data.news import fetch_news
from fiserver.core.data.types import NewsItem

__all__ = ["fetch_ohlcv", "fetch_price", "fetch_volume", "fetch_news", "NewsItem"]

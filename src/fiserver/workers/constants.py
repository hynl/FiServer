"""Redis key constants and TTL values shared between workers and MCP tools."""

# --- Redis Keys ---

# LLM-generated summary of the latest ETH news batch.
# Written by the Celery worker; read by the FastMCP get_latest_news_context tool.
REDIS_KEY_ETH_NEWS_SUMMARY = "fiserver:news:eth:summary"

# JSON list of the raw NewsItem dicts from the latest fetch.
# Useful for debugging or if the MCP tool needs structured data.
REDIS_KEY_ETH_NEWS_ARTICLES = "fiserver:news:eth:articles"

# --- TTL (seconds) ---

# 1 hour — the Beat task refreshes every 5 min so this is a generous safety net.
NEWS_SUMMARY_TTL = 3_600

# 1 hour
NEWS_ARTICLES_TTL = 3_600

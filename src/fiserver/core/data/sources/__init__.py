"""News source adapters package.

Importing this package auto-registers all built-in sources by triggering
their module-level @register_source decorators.
"""

from fiserver.core.data.sources import cryptopanic  # noqa: F401 — triggers registration
from fiserver.core.data.sources.base import NewsSource
from fiserver.core.data.sources.registry import (
    get_all_sources,
    get_source,
    list_source_ids,
    register_source,
)

__all__ = [
    "NewsSource",
    "register_source",
    "get_source",
    "get_all_sources",
    "list_source_ids",
]

"""News source registry — a simple decorator-based plugin system.

Usage
-----
Register a new source:

    from fiserver.core.data.sources.registry import register_source
    from fiserver.core.data.sources.base import NewsSource

    @register_source("my_source")
    class MySource(NewsSource):
        ...

Retrieve sources anywhere:

    from fiserver.core.data.sources.registry import get_source, get_all_sources
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fiserver.core.data.sources.base import NewsSource

_registry: dict[str, type["NewsSource"]] = {}


def register_source(source_id: str):
    """Class decorator that registers a NewsSource implementation."""

    def decorator(cls: type["NewsSource"]) -> type["NewsSource"]:
        cls.source_id = source_id
        _registry[source_id] = cls
        return cls

    return decorator


def get_source(source_id: str) -> "NewsSource":
    """Instantiate and return a registered source by its ID."""
    if source_id not in _registry:
        registered = list(_registry.keys())
        raise KeyError(f"Unknown news source '{source_id}'. Registered: {registered}")
    return _registry[source_id]()


def get_all_sources() -> list["NewsSource"]:
    """Return one instance of every registered news source."""
    return [cls() for cls in _registry.values()]


def list_source_ids() -> list[str]:
    """Return all registered source IDs."""
    return list(_registry.keys())

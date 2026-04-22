"""Centralised LLM factory for the brain layer.

All LLM instantiation in the project (graphs, skills, workers) should go
through ``get_llm()`` so that model selection, provider switching, and
per-tier configuration are managed in a single place.

Tier semantics
--------------
ADVANCED  — complex multi-step reasoning, ReAct agent loops.
            Default: gpt-4o  (or whatever llm_advanced_* resolves to)
STANDARD  — structured outputs, batch scoring, moderate-complexity tasks.
            Default: gpt-4o-mini
EFFICIENT — high-frequency, low-cost tasks: summaries, simple classification.
            Default: gpt-4o-mini

Switching providers
-------------------
Set the relevant env vars in .env without touching Python code::

    LLM_STANDARD_PROVIDER=google_genai
    LLM_STANDARD_MODEL=gemini-2.0-flash
    GOOGLE_API_KEY=your_key_here

Supported providers: "openai" | "google_genai" | "anthropic"

Optional provider packages (install only what you need):
    pip install langchain-google-genai   # for google_genai
    pip install langchain-anthropic      # for anthropic
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel

from fiserver.config import settings


class ModelTier(StrEnum):
    """Capability tier used to select the right model for each task type."""

    ADVANCED  = "advanced"   # 高级：复杂推理 / ReAct agent
    STANDARD  = "standard"   # 中级：结构化输出 / 中等复杂度
    EFFICIENT = "efficient"  # 效率：摘要 / 分类 / 高频低成本


def get_llm(
    tier: ModelTier = ModelTier.STANDARD,
    temperature: float = 0.0,
    max_tokens: int | None = None,
) -> BaseChatModel:
    """Return a configured chat model for the requested tier.

    The returned type is ``BaseChatModel`` so callers are fully decoupled
    from the underlying provider — ``.bind_tools()``, ``.with_structured_output()``,
    and ``.ainvoke()`` all work identically regardless of which provider is active.

    Args:
        tier:        Capability tier (ADVANCED / STANDARD / EFFICIENT).
        temperature: Sampling temperature (default 0.0 for deterministic output).
        max_tokens:  Optional hard cap on output tokens.

    Returns:
        A ready-to-use ``BaseChatModel`` instance.

    Raises:
        ValueError: If the configured provider string is not supported.
    """
    _tier_cfg = {
        ModelTier.ADVANCED:  (settings.llm_advanced_provider,  settings.llm_advanced_model),
        ModelTier.STANDARD:  (settings.llm_standard_provider,  settings.llm_standard_model),
        ModelTier.EFFICIENT: (settings.llm_efficient_provider, settings.llm_efficient_model),
    }
    provider, model = _tier_cfg[tier]

    kwargs: dict[str, Any] = {"model": model, "temperature": temperature}
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens

    if provider == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(api_key=settings.openai_api_key, **kwargs)  # type: ignore[arg-type]

    if provider == "google_genai":
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise ImportError(
                "Provider 'google_genai' requires langchain-google-genai. "
                "Install it with: pip install langchain-google-genai"
            ) from exc
        return ChatGoogleGenerativeAI(google_api_key=settings.google_api_key, **kwargs)  # type: ignore[arg-type]

    if provider == "anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError as exc:
            raise ImportError(
                "Provider 'anthropic' requires langchain-anthropic. "
                "Install it with: pip install langchain-anthropic"
            ) from exc
        return ChatAnthropic(api_key=settings.anthropic_api_key, **kwargs)  # type: ignore[arg-type]

    raise ValueError(
        f"Unsupported LLM provider: '{provider}'. "
        "Supported values: 'openai', 'google_genai', 'anthropic'."
    )

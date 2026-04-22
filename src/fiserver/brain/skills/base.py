"""Base class for all brain skills."""

from __future__ import annotations

from pydantic import BaseModel


class SkillResult(BaseModel):
    """Common base for every skill's return type.

    Subclasses add domain-specific fields.  The ``to_prompt_str`` method
    formats the result as a clean, LLM-readable string for use inside
    LangChain tool wrappers; MCP wrappers skip it and return the Pydantic
    model directly so the caller gets structured JSON.
    """

    skill_name: str
    summary: str

    def to_prompt_str(self) -> str:
        """Default rendering: just the summary.

        Subclasses should override this to expose richer context to the LLM.
        """
        return f"[{self.skill_name}]\n{self.summary}"

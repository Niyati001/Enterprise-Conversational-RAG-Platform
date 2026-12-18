from __future__ import annotations

from collections.abc import Iterator
from typing import Protocol

from app.core.config import settings


class LLMProvider(Protocol):
    def generate(self, prompt: str) -> str: ...

    def stream(self, prompt: str) -> Iterator[str]: ...


class LocalLLMProvider:
    """Deterministic local provider for offline testing.

    Builds a grounded answer directly from retrieved context chunks with inline [1], [2] citations.
    """

    def generate(self, prompt: str) -> str:
        return "".join(self.stream(prompt))

    def stream(self, prompt: str) -> Iterator[str]:
        # The prompt contains numbered context chunks. We extract them and synthesize an answer.
        import re

        # Extract context chunks from prompt (format: "[1] chunk text...")
        chunk_pattern = r"^\[(\d+)\]\s+(.+)$"
        chunks = []
        for line in prompt.split("\n"):
            match = re.match(chunk_pattern, line.strip())
            if match:
                chunks.append((int(match.group(1)), match.group(2)))

        if not chunks:
            yield "I don't have enough information to answer this question."
            return

        # Build a concise grounded answer citing the first few chunks
        answer_parts = []
        for _idx, (num, text) in enumerate(chunks[:3]):
            # Take first sentence or first 100 chars
            snippet = text.split(".")[0]
            if len(snippet) > 100:
                snippet = snippet[:100] + "..."
            answer_parts.append(f"{snippet} [{num}]")

        answer = " ".join(answer_parts)
        yield answer


def get_llm_provider() -> LLMProvider:
    """Factory to get the configured LLM provider."""
    if settings.llm_provider == "local":
        return LocalLLMProvider()
    # Future: OpenAI, Anthropic, Ollama providers can be added here
    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")
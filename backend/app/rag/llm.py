from __future__ import annotations

import re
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
        chunk_pattern = r"^\[(\d+)\]\s+(.+)$"
        chunks = []
        for line in prompt.split("\n"):
            match = re.match(chunk_pattern, line.strip())
            if match:
                chunks.append((int(match.group(1)), match.group(2)))

        if not chunks:
            yield "I don't have enough information to answer this question."
            return

        answer_parts = []
        for _idx, (num, text) in enumerate(chunks[:3]):
            snippet = text.split(".")[0]
            if len(snippet) > 100:
                snippet = snippet[:100] + "..."
            answer_parts.append(f"{snippet} [{num}]")

        yield " ".join(answer_parts)


class OpenAIProvider:
    """Real LLM provider using OpenAI (or any OpenAI-compatible API like Groq/Ollama)."""

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str | None = None,
        temperature: float = 0.0,
    ) -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.temperature = temperature
        self.system_prompt = (
            "You are a precise regulatory intelligence assistant. "
            "Answer the question using ONLY the numbered context chunks provided. "
            "Cite every factual claim inline using the chunk numbers like [1], [2]. "
            "Do NOT use markdown formatting like **bold** or *italics*; reply in plain text. "
            "If the context does not contain the answer, say you do not have enough information."
        )

    def generate(self, prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
        )
        return response.choices[0].message.content or ""

    def stream(self, prompt: str) -> Iterator[str]:
        stream = self.client.chat.completions.create(
            model=self.model,
            temperature=self.temperature,
            stream=True,
            messages=[
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
        )
        for chunk in stream:
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


def get_llm_provider() -> LLMProvider:
    """Factory to get the configured LLM provider."""
    if settings.llm_provider == "local":
        return LocalLLMProvider()

    if settings.llm_provider == "openai":
        if not settings.llm_api_key:
            raise ValueError("LLM_API_KEY must be set when LLM_PROVIDER=openai")
        return OpenAIProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            base_url=settings.llm_base_url or None,
        )

    raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")

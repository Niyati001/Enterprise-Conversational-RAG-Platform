from __future__ import annotations

import hashlib
import math
from typing import Protocol

from app.core.config import settings


class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalEmbeddingProvider:
    """Deterministic hash-based embedder for offline testing only."""

    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_to_vector(t) for t in texts]

    def _hash_to_vector(self, text: str) -> list[float]:
        h = hashlib.shake_256(text.encode()).digest(self.dim * 8)
        vec = [
            int.from_bytes(h[i : i + 8], "little") / (2**64 - 1)
            for i in range(0, len(h), 8)
        ]
        norm = math.sqrt(sum(x * x for x in vec))
        return [x / norm for x in vec] if norm else [0.0] * self.dim


class OpenAIEmbeddingProvider:
    """Real semantic embedding provider using OpenAI (or compatible API)."""

    def __init__(
        self,
        api_key: str,
        model: str,
        dim: int = 384,
        base_url: str | None = None,
    ) -> None:
        from openai import OpenAI

        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = self.client.embeddings.create(
            model=self.model,
            input=texts,
            dimensions=self.dim,
        )
        return [item.embedding for item in response.data]


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "local":
        return LocalEmbeddingProvider(dim=settings.embedding_dim)

    if settings.embedding_provider == "openai":
        api_key = settings.embedding_api_key or settings.llm_api_key
        if not api_key:
            raise ValueError(
                "EMBEDDING_API_KEY (or LLM_API_KEY) must be set when EMBEDDING_PROVIDER=openai"
            )
        return OpenAIEmbeddingProvider(
            api_key=api_key,
            model=settings.embedding_model,
            dim=settings.embedding_dim,
            base_url=settings.embedding_base_url or None,
        )

    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")


def embed_text(text: str) -> list[float]:
    return get_embedding_provider().embed([text])[0]


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_embedding_provider().embed(texts)

import hashlib
import math
from typing import Protocol

from app.core.config import settings


class EmbeddingProvider(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class LocalEmbeddingProvider:
    def __init__(self, dim: int = 384) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._hash_to_vector(t) for t in texts]

    def _hash_to_vector(self, text: str) -> list[float]:
        h = hashlib.shake_256(text.encode()).digest(self.dim * 8)
        vec = [int.from_bytes(h[i : i + 8], "little") / (2**64 - 1) for i in range(0, len(h), 8)]
        norm = math.sqrt(sum(x * x for x in vec))
        return [x / norm for x in vec] if norm else [0.0] * self.dim


def get_embedding_provider() -> EmbeddingProvider:
    if settings.embedding_provider == "local":
        return LocalEmbeddingProvider(dim=settings.embedding_dim)
    raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")


def embed_text(text: str) -> list[float]:
    return get_embedding_provider().embed([text])[0]


def embed_texts(texts: list[str]) -> list[list[float]]:
    return get_embedding_provider().embed(texts)
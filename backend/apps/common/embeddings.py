from abc import ABC, abstractmethod
from functools import lru_cache

import httpx
from django.conf import settings

from apps.common.llm import LLMNotConfiguredError


class EmbeddingDimMismatch(Exception):
    pass


class EmbeddingClient(ABC):
    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]: ...


class LocalEmbeddingClient(EmbeddingClient):
    def __init__(self, model_name: str, dim: int):
        self.model_name = model_name
        self.dim = dim
        self._cached_model = None

    def _model(self):
        if self._cached_model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise RuntimeError(
                    "Install requirements/embeddings-local.txt or set EMBEDDING_PROVIDER=api"
                ) from exc
            self._cached_model = SentenceTransformer(self.model_name)
        return self._cached_model

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        encoded = self._model().encode(texts, normalize_embeddings=True)
        vectors = [[float(value) for value in vector] for vector in encoded]
        for vector in vectors:
            if len(vector) != self.dim:
                raise EmbeddingDimMismatch(
                    f"Expected {self.dim} dimensions, got {len(vector)}. "
                    "Set EMBEDDING_DIM to match the local model."
                )
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


class ApiEmbeddingClient(EmbeddingClient):
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        dim: int,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.dim = dim
        self.timeout = timeout
        self.transport = transport

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self.api_key:
            raise LLMNotConfiguredError("Embedding API key is not configured")
        body = {"model": self.model, "input": list(texts), "dimensions": self.dim}
        try:
            with httpx.Client(transport=self.transport, timeout=self.timeout) as client:
                response = client.post(
                    f"{self.base_url}/embeddings",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
        except httpx.HTTPError as exc:
            raise RuntimeError(f"Embedding request failed: {exc}") from exc
        if response.status_code >= 400:
            raise RuntimeError(f"Embedding provider error ({response.status_code})")
        payload = response.json()
        data = sorted(payload.get("data") or [], key=lambda item: item.get("index", 0))
        if len(data) != len(texts):
            raise RuntimeError("Embedding provider returned an unexpected number of vectors")
        vectors = [[float(value) for value in (item.get("embedding") or [])] for item in data]
        for vector in vectors:
            if len(vector) != self.dim:
                raise EmbeddingDimMismatch(
                    f"Expected {self.dim} dimensions, got {len(vector)}. "
                    "Set EMBEDDING_DIM or EMBEDDING_MODEL accordingly."
                )
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]


@lru_cache(maxsize=1)
def _local_client(model: str, dim: int) -> LocalEmbeddingClient:
    # Keeps the loaded model, which takes gigabytes and many seconds to load.
    return LocalEmbeddingClient(model, dim)


def get_embedding_client() -> EmbeddingClient:
    provider = settings.EMBEDDING_PROVIDER
    dim = int(settings.EMBEDDING_DIM)
    if provider == "local":
        return _local_client(settings.EMBEDDING_MODEL, dim)
    if provider == "api":
        base_url = settings.EMBEDDING_API_BASE_URL or settings.LLM_BASE_URL
        api_key = settings.EMBEDDING_API_KEY or settings.LLM_API_KEY
        return ApiEmbeddingClient(
            base_url=base_url,
            api_key=api_key,
            model=settings.EMBEDDING_MODEL,
            dim=dim,
        )
    raise ValueError(f"Unknown EMBEDDING_PROVIDER: {provider!r}")

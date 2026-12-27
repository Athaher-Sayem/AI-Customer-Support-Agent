import json
import sys

import httpx
import pytest

import apps.common.embeddings as embeddings
from apps.common.embeddings import (
    ApiEmbeddingClient,
    EmbeddingDimMismatch,
    LocalEmbeddingClient,
    get_embedding_client,
)
from apps.common.llm import LLMNotConfiguredError


def vector(value, dim=1024):
    return [value] * dim


def api_client(handler, **kwargs):
    options = {
        "base_url": "https://embed.example/v1",
        "api_key": "embed-key",
        "model": "text-embedding-3-small",
        "dim": 1024,
        "transport": httpx.MockTransport(handler),
    }
    options.update(kwargs)
    return ApiEmbeddingClient(**options)


def test_importing_module_does_not_import_sentence_transformers():
    assert "sentence_transformers" not in sys.modules


def test_local_client_reports_missing_optional_dependency():
    client = LocalEmbeddingClient("BAAI/bge-m3", 1024)
    with pytest.raises(RuntimeError, match="embeddings-local"):
        client.embed_query("hello")


def test_api_client_sends_model_input_and_dimensions_and_orders_by_index():
    seen = []

    def handler(request):
        seen.append(request)
        body = json.loads(request.content)
        assert body["input"] == ["first", "second"]
        return httpx.Response(
            200,
            json={
                "data": [
                    {"index": 1, "embedding": vector(0.2)},
                    {"index": 0, "embedding": vector(0.1)},
                ]
            },
        )

    client = api_client(handler)
    result = client.embed_texts(["first", "second"])
    assert result == [vector(0.1), vector(0.2)]
    request = seen[0]
    assert str(request.url) == "https://embed.example/v1/embeddings"
    assert request.headers["authorization"] == "Bearer embed-key"
    body = json.loads(request.content)
    assert body["model"] == "text-embedding-3-small"
    assert body["dimensions"] == 1024


def test_api_dimension_mismatch_raises():
    def handler(request):
        return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.1, 0.2, 0.3]}]})

    with pytest.raises(EmbeddingDimMismatch):
        api_client(handler).embed_query("hello")


def test_api_key_falls_back_to_llm_api_key(settings):
    settings.EMBEDDING_PROVIDER = "api"
    settings.EMBEDDING_MODEL = "text-embedding-3-small"
    settings.EMBEDDING_DIM = 1024
    settings.EMBEDDING_API_BASE_URL = "https://embed.example/v1"
    settings.EMBEDDING_API_KEY = ""
    settings.LLM_API_KEY = "llm-fallback-key"
    client = get_embedding_client()
    assert isinstance(client, ApiEmbeddingClient)
    assert client.api_key == "llm-fallback-key"
    settings.EMBEDDING_API_KEY = "explicit-embed-key"
    assert get_embedding_client().api_key == "explicit-embed-key"


def test_factory_reads_provider_setting(settings):
    settings.EMBEDDING_PROVIDER = "local"
    settings.EMBEDDING_MODEL = "BAAI/bge-m3"
    settings.EMBEDDING_DIM = 1024
    client = get_embedding_client()
    assert isinstance(client, LocalEmbeddingClient)
    assert client.model_name == "BAAI/bge-m3" and client.dim == 1024
    settings.EMBEDDING_PROVIDER = "bogus"
    with pytest.raises(ValueError):
        get_embedding_client()


def test_blank_api_key_raises_not_configured():
    client = ApiEmbeddingClient(base_url="https://embed.example/v1", api_key="", model="m", dim=4)
    with pytest.raises(LLMNotConfiguredError):
        client.embed_query("hello")


def test_fake_embedder_is_deterministic_and_grouped(fake_embeddings):
    first = fake_embeddings.embed_query("return policy")
    second = fake_embeddings.embed_query("return policy")
    assert first == second
    assert len(first) == 1024
    assert abs(sum(v * v for v in first) ** 0.5 - 1.0) < 1e-6
    fake_embeddings.set_group(["refund please", "money back"], vector(0.5))
    assert fake_embeddings.embed_query("refund please") == vector(0.5)
    assert fake_embeddings.embed_query("money back") == fake_embeddings.embed_query("refund please")
    assert fake_embeddings.embed_query("a") != fake_embeddings.embed_query("b")
    assert fake_embeddings.embed_texts(["a", "b"]) == [
        fake_embeddings.embed_query("a"),
        fake_embeddings.embed_query("b"),
    ]
    assert embeddings.get_embedding_client() is fake_embeddings


def test_local_client_is_reused_so_the_model_loads_once(settings):
    settings.EMBEDDING_PROVIDER = "local"
    assert get_embedding_client() is get_embedding_client()

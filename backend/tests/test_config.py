import pytest
from pydantic import ValidationError

from app.core.config import ROOT_DIR, Settings


@pytest.fixture
def make_settings(monkeypatch):
    # Prevent local environment variables from affecting
    # validation tests.
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
        monkeypatch.delenv(name.lower(), raising=False)

    def factory(**overrides):
        values = {
            "database_url": (
                "postgresql+psycopg://test:test@127.0.0.1:5433/ragcite_test"
            ),
            "jwt_secret": "x" * 48,
            "app_env": "testing",
            "debug": False,
        }

        values.update(overrides)

        return Settings(
            _env_file=None,
            **values,
        )

    return factory


def test_valid_settings(make_settings):
    settings = make_settings()

    assert settings.embedding_dimension == 768
    assert settings.jwt_algorithm == "HS256"
    assert settings.retrieval_top_k == 8
    assert settings.rrf_k == 10


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        (
            {"jwt_secret": "short"},
            "JWT_SECRET must be at least 32 bytes",
        ),
        (
            {
                "jwt_secret": ("replace_with_your_generated_secret"),
            },
            "JWT_SECRET must not use the example value",
        ),
        (
            {"jwt_algorithm": "none"},
            "Only HS256 is supported",
        ),
        (
            {"chunk_size": 0},
            "chunk_size must be greater than zero",
        ),
        (
            {"chunk_overlap": -1},
            "Invalid chunk overlap",
        ),
        (
            {"chunk_size": 800, "chunk_overlap": 800},
            "Invalid chunk overlap",
        ),
        (
            {"embedding_dimension": 384},
            "Current database requires 768-dimensional embeddings",
        ),
        (
            {"rag_min_similarity": -0.1},
            "RAG similarity must be between zero and one",
        ),
        (
            {"rag_min_similarity": 1.1},
            "RAG similarity must be between zero and one",
        ),
        (
            {"llm_temperature": 1.5},
            "LLM temperature must be between zero and one",
        ),
        (
            {"llm_max_retries": -1},
            "LLM retries cannot be negative",
        ),
        (
            {"llm_retry_delay_seconds": -1},
            "Retry delay cannot be negative",
        ),
        (
            {"db_max_overflow": -1},
            "Database overflow cannot be negative",
        ),
        (
            {"retrieval_top_k": 21},
            "Retrieval top_k must be between 1 and 20",
        ),
        (
            {"vector_search_weight": -1.0},
            "Invalid retrieval weights",
        ),
        (
            {"keyword_search_weight": -1.0},
            "Invalid retrieval weights",
        ),
        (
            {
                "vector_search_weight": 0.0,
                "keyword_search_weight": 0.0,
            },
            "Invalid retrieval weights",
        ),
        (
            {
                "llm_primary_provider": "gemini",
                "llm_fallback_provider": "gemini",
                "llm_fallback_enabled": True,
            },
            "Primary and fallback providers must differ",
        ),
        (
            {
                "app_env": "production",
                "debug": True,
            },
            "DEBUG must be disabled in production",
        ),
        (
            {
                "app_env": "production",
                "cors_allowed_origins": ["*"],
            },
            "Wildcard CORS is not allowed in production",
        ),
        (
            {"keyword_rank_normalization": 3},
            "Unsupported keyword rank normalization",
        ),
        (
            {"rate_limit_chat_per_minute": 0},
            "rate_limit_chat_per_minute must be greater than zero",
        ),
        (
            {"max_active_ingestions": 0},
            "max_active_ingestions must be greater than zero",
        ),
    ],
)
def test_invalid_settings(
    make_settings,
    overrides,
    message,
):
    with pytest.raises(
        ValidationError,
        match=message,
    ):
        make_settings(**overrides)


def test_production_settings(make_settings):
    settings = make_settings(
        app_env="production",
        debug=False,
        cors_allowed_origins=[
            "https://ragcite.example.com",
        ],
    )

    assert settings.app_env == "production"
    assert not settings.debug


def test_embedding_cache_path(make_settings):
    settings = make_settings(
        embedding_cache_dir="backend/test-model-cache",
    )

    assert (
        settings.embedding_cache_path
        == (ROOT_DIR / "backend/test-model-cache").resolve()
    )


def test_same_provider_without_fallback(make_settings):
    settings = make_settings(
        llm_primary_provider="gemini",
        llm_fallback_provider="gemini",
        llm_fallback_enabled=False,
    )

    assert not settings.llm_fallback_enabled

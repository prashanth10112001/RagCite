from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "RagCite"
    app_env: str = "development"
    debug: bool = False

    database_url: str

    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    groq_api_key: str = ""
    gemini_api_key: str = ""

    embedding_model: str = "BAAI/bge-base-en-v1.5"

    max_file_size_mb: int = 10
    max_extracted_chars: int = 1_000_000
    max_chunks_per_document: int = 2000

    chunk_size: int = 800
    chunk_overlap: int = 100

    embedding_batch_size: int = 16
    embedding_threads: int = 2
    embedding_cache_dir: str = "backend/.model_cache"

    embedding_dimension: int = 768
    db_pool_size: int = 5
    db_max_overflow: int = 10

    vector_search_top_k: int = 20
    keyword_search_top_k: int = 20
    retrieval_top_k: int = 8
    keyword_relaxed_search_enabled: bool = False
    keyword_rank_normalization: int = 0

    rrf_k: int = 10

    vector_search_weight: float = 1.0
    keyword_search_weight: float = 0.3

    max_query_length: int = 2000

    llm_primary_provider: Literal["gemini", "groq"] = "gemini"
    llm_fallback_provider: Literal["gemini", "groq"] = "groq"
    llm_fallback_enabled: bool = True

    gemini_model: str = "gemini-3.5-flash-lite"
    groq_model: str = "openai/gpt-oss-20b"

    llm_temperature: float = 0.2
    llm_max_output_tokens: int = 2048

    llm_first_token_timeout_seconds: float = 25
    llm_stream_idle_timeout_seconds: float = 30

    llm_max_retries: int = 1
    llm_retry_delay_seconds: float = 2

    # RAG configuration
    rag_min_similarity: float = 0.50
    rag_max_context_chars: int = 12000

    rag_history_max_messages: int = 6
    rag_history_max_chars: int = 6000

    rag_query_rewrite_enabled: bool = True
    rag_query_rewrite_timeout_seconds: float = 15

    rag_max_generation_seconds: float = 120

    # API security
    cors_allowed_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Logging
    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
    ] = "INFO"

    log_json: bool = True

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_auth_per_minute: int = 10
    rate_limit_chat_per_minute: int = 10
    rate_limit_search_per_minute: int = 30
    rate_limit_upload_per_minute: int = 5
    rate_limit_max_keys: int = 10000

    # Resource management
    max_active_ingestions: int = 3
    max_active_chats: int = 5
    db_pool_timeout_seconds: float = 15

    # SSE
    sse_heartbeat_seconds: float = 15

    # Recovery
    recover_interrupted_jobs_on_startup: bool = True

    # Guardrails
    prompt_injection_detection_enabled: bool = True

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validate_settings(self):

        positive_settings = (
            "jwt_access_token_expire_minutes",
            "max_file_size_mb",
            "max_extracted_chars",
            "max_chunks_per_document",
            "chunk_size",
            "embedding_batch_size",
            "embedding_threads",
            "db_pool_size",
            "vector_search_top_k",
            "keyword_search_top_k",
            "retrieval_top_k",
            "rrf_k",
            "max_query_length",
            "llm_max_output_tokens",
            "llm_first_token_timeout_seconds",
            "llm_stream_idle_timeout_seconds",
            "rag_max_context_chars",
            "rag_history_max_messages",
            "rag_history_max_chars",
            "rag_query_rewrite_timeout_seconds",
            "rag_max_generation_seconds",
            "rate_limit_auth_per_minute",
            "rate_limit_chat_per_minute",
            "rate_limit_search_per_minute",
            "rate_limit_upload_per_minute",
            "rate_limit_max_keys",
            "max_active_ingestions",
            "max_active_chats",
            "db_pool_timeout_seconds",
            "sse_heartbeat_seconds",
        )

        for name in positive_settings:
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} must be greater than zero")

        if len(self.jwt_secret.encode()) < 32:
            raise ValueError("JWT_SECRET must be at least 32 bytes")

        if self.jwt_secret == "replace_with_your_generated_secret":
            raise ValueError("JWT_SECRET must not use the example value")

        if self.jwt_algorithm != "HS256":
            raise ValueError("Only HS256 is supported")

        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("Invalid chunk overlap")

        if self.embedding_dimension != 768:
            raise ValueError("Current database requires 768-dimensional embeddings")

        if not 0 <= self.rag_min_similarity <= 1:
            raise ValueError("RAG similarity must be between zero and one")

        if not 0 <= self.llm_temperature <= 1:
            raise ValueError("LLM temperature must be between zero and one")

        if self.llm_max_retries < 0:
            raise ValueError("LLM retries cannot be negative")

        if self.llm_retry_delay_seconds < 0:
            raise ValueError("Retry delay cannot be negative")

        if self.db_max_overflow < 0:
            raise ValueError("Database overflow cannot be negative")

        if not 1 <= self.retrieval_top_k <= 20:
            raise ValueError("Retrieval top_k must be between 1 and 20")

        if (
            self.vector_search_weight < 0
            or self.keyword_search_weight < 0
            or (self.vector_search_weight + self.keyword_search_weight) <= 0
        ):
            raise ValueError("Invalid retrieval weights")

        if (
            self.llm_fallback_enabled
            and self.llm_primary_provider == self.llm_fallback_provider
        ):
            raise ValueError("Primary and fallback providers must differ")

        if self.app_env == "production":
            if self.debug:
                raise ValueError("DEBUG must be disabled in production")

            if "*" in self.cors_allowed_origins:
                raise ValueError("Wildcard CORS is not allowed in production")

        if self.keyword_rank_normalization not in {0, 1, 2, 4, 8, 16, 32}:
            raise ValueError("Unsupported keyword rank normalization")

        return self

    @property
    def embedding_cache_path(self) -> Path:
        return (ROOT_DIR / self.embedding_cache_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

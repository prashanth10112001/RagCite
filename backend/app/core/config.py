from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "CiteRelay"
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
    retrieval_top_k: int = 5

    rrf_k: int = 60

    vector_search_weight: float = 1.0
    keyword_search_weight: float = 1.0

    max_query_length: int = 2000

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        extra="ignore",
    )

    @property
    def embedding_cache_path(self) -> Path:
        return (ROOT_DIR / self.embedding_cache_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

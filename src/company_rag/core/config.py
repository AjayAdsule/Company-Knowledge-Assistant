"""Explicit, validated configuration without model availability assumptions."""

from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class GuardrailSettings(BaseSettings):
    """Select a separate classifier model without guessing a model ID."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
        hide_input_in_errors=True,
    )

    guardrail_provider: Literal["gemini", "qwen"] = "qwen"
    guardrail_model: str = Field(min_length=1)


class InputGuardrailSettings(BaseSettings):
    """Question limits, independent of model credentials."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    max_question_length: int = Field(default=2000, ge=1)


class EmbeddingSettings(BaseSettings):
    """Embedding configuration, independent of Gemini and Qwen credentials."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", str_strip_whitespace=True
    )

    embedding_model: str = Field(min_length=1)
    embedding_dimensions: int = Field(default=384, ge=1)


class VectorSettings(BaseSettings):
    """Qdrant endpoint shared by indexing and retrieval."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    qdrant_url: str = "http://localhost:6333"


class RetrievalSettings(BaseSettings):
    """Relevance cutoff for direct uploaded-document retrieval."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    minimum_chunk_score: float = Field(default=0.35, ge=0, le=1)


class RerankerSettings(BaseSettings):
    """Credentials and timeout for Qwen3 chunk reranking."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
        hide_input_in_errors=True,
    )

    dashscope_api_key: SecretStr | None = None
    qwen_base_url: str | None = None
    qwen_rerank_timeout_seconds: float = Field(default=30, gt=0, le=120)


class MemorySettings(BaseSettings):
    """Chat memory settings for PostgreSQL STM and Mem0 LTM."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        str_strip_whitespace=True,
        hide_input_in_errors=True,
    )

    memory_enabled: bool = False
    memory_collection_name: str = Field(default="user_memories", pattern=r"^[a-zA-Z0-9_-]+$")
    memory_history_window: int = Field(default=10, ge=1, le=50)
    memory_top_k: int = Field(default=5, ge=1, le=20)


class Settings(BaseSettings):
    """Load environment variables over the local .env file."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", hide_input_in_errors=True
    )

    ai_provider: Literal["gemini", "qwen"] = "gemini"
    gemini_enabled: bool = True
    google_api_key: SecretStr | None = None
    gemini_model: str | None = None
    dashscope_api_key: SecretStr | None = None
    qwen_model: str | None = None
    qwen_base_url: str | None = None
    judge_model: str | None = None

    @field_validator("*", mode="before")
    @classmethod
    def strip_empty_values(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @model_validator(mode="after")
    def require_selected_provider(self) -> "Settings":
        if not self.gemini_enabled:
            self.ai_provider = "qwen"
        required = (
            ("google_api_key", "gemini_model")
            if self.ai_provider == "gemini"
            else ("dashscope_api_key", "qwen_model", "qwen_base_url")
        )
        missing = [name.upper() for name in required if not getattr(self, name)]
        if missing:
            raise ValueError("Set required environment variables: " + ", ".join(missing))
        if self.ai_provider == "qwen":
            from urllib.parse import urlsplit

            endpoint = urlsplit(self.qwen_base_url or "")
            if (
                endpoint.scheme != "https"
                or not endpoint.hostname
                or endpoint.username
                or endpoint.password
                or endpoint.query
                or endpoint.fragment
            ):
                raise ValueError(
                    "QWEN_BASE_URL must be an HTTPS endpoint without credentials or query"
                )
        return self


class AuthSettings(BaseSettings):
    """Required private configuration for HTTP authentication only."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    database_url: SecretStr
    jwt_secret: SecretStr = Field(min_length=32)
    access_token_minutes: int = Field(default=30, ge=1, le=60)
    jwt_issuer: str = "company-rag"
    jwt_audience: str = "company-rag-api"
    google_oauth_client_id: str | None = None

    @field_validator("database_url")
    @classmethod
    def require_postgres(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must use postgresql+psycopg://")
        return value


def get_auth_settings() -> AuthSettings:
    return AuthSettings()


class FrontendSettings(BaseSettings):
    """Allowed browser origin for the local frontend API client."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    frontend_origin: str = "http://127.0.0.1:5173"


class QueueSettings(BaseSettings):
    """Redis ingestion connection, independent of model and account credentials."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    redis_url: SecretStr = SecretStr("redis://127.0.0.1:6379/0")
    ingestion_queue_name: str = Field(default="document-ingestion", pattern=r"^[a-zA-Z0-9_-]+$")
    queue_operation_timeout_seconds: float = Field(default=5, gt=0, le=60)

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: SecretStr) -> SecretStr:
        from urllib.parse import urlsplit

        url = urlsplit(value.get_secret_value())
        if url.scheme not in {"redis", "rediss"} or not url.hostname:
            raise ValueError("REDIS_URL must use redis:// or rediss:// with a host")
        return value

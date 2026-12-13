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

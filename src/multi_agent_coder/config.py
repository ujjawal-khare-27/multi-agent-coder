"""Configuration management using Pydantic settings."""

from pathlib import Path
from typing import Any

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class AnthropicSettings(BaseSettings):
    """Anthropic API settings for Problem Agent."""

    model_config = SettingsConfigDict(env_prefix="ANTHROPIC_", extra="ignore")

    api_key: str = Field(default="", description="Anthropic API key")
    model: str = Field(default="claude-sonnet-4-20250514", description="Model to use")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, gt=0)
    base_url: str | None = None


class OpenAISettings(BaseSettings):
    """OpenAI API settings for Refinement Agent."""

    model_config = SettingsConfigDict(env_prefix="OPENAI_", extra="ignore")

    api_key: str = Field(default="", description="OpenAI API key")
    model: str = Field(default="gpt-4-turbo-preview", description="Model to use")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=4096, gt=0)
    base_url: str | None = None


class SessionSettings(BaseSettings):
    """Session persistence settings."""

    model_config = SettingsConfigDict(env_prefix="SESSION_", extra="ignore")

    storage_path: Path = Field(default=Path("./sessions"))
    auto_save: bool = Field(default=True)
    save_interval_seconds: int = Field(default=60, gt=0)


class Settings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # General settings
    max_iterations: int = Field(default=10, gt=0)
    verbose: bool = Field(default=False)
    log_level: str = Field(default="INFO")

    # Sub-settings
    anthropic: AnthropicSettings = Field(default_factory=AnthropicSettings)
    openai: OpenAISettings = Field(default_factory=OpenAISettings)
    session: SessionSettings = Field(default_factory=SessionSettings)

    @model_validator(mode="before")
    @classmethod
    def load_nested_settings(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Load nested settings from environment."""
        # Nested settings are loaded automatically by their own env_prefix
        return data


def load_settings() -> Settings:
    """Load settings from environment and .env file."""
    return Settings()

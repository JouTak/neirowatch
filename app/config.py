from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    github_token: str
    onlysq_token: str
    webhook_secret: str
    onlysq_model: str = "qwen2.5-coder-32b-instruct"
    max_diff_chars: int = 12_000
    bot_comment_marker: str = "<!-- neirowatch-review -->"

    @field_validator("github_token", "onlysq_token")
    @classmethod
    def must_not_be_empty(cls, v: str, info) -> str:
        if not v.strip():
            raise ValueError(f"{info.field_name} must not be empty")
        return v

    @field_validator("webhook_secret")
    @classmethod
    def secret_must_be_strong(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("WEBHOOK_SECRET must be set")
        if len(v) < 20:
            raise ValueError(
                "WEBHOOK_SECRET is too short (min 20 chars). "
                "Generate one with: openssl rand -hex 32"
            )
        return v


settings = Settings()

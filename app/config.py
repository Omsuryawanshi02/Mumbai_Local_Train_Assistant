"""Application configuration.

Every value can be overridden with an environment variable or a line in the
project-root ``.env`` file. Settings are deliberately permissive at import
time: missing credentials only raise when the feature that needs them is used,
so ``/health`` and the chat page keep working while you are setting keys.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.errors import MissingCredentialError

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    app_name: str = Field(default="Mumbai Local Train Assistant", validation_alias="APP_NAME")
    environment: str = Field(default="development", validation_alias="ENVIRONMENT")

    # --- Gemini (answer generation through Google ADK) -------------------
    google_api_key: SecretStr | None = Field(default=None, validation_alias="GOOGLE_API_KEY")
    gemini_model: str = Field(default="gemini-3.5-flash-lite", validation_alias="GEMINI_MODEL")
    gemini_input_usd_per_mtok: float = Field(default=0.0, validation_alias="GEMINI_INPUT_USD_PER_MTOK")
    gemini_output_usd_per_mtok: float = Field(default=0.0, validation_alias="GEMINI_OUTPUT_USD_PER_MTOK")

    # --- NVIDIA NIM (embeddings only) ------------------------------------
    nvidia_api_key: SecretStr | None = Field(default=None, validation_alias="NVIDIA_API_KEY")
    nvidia_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        validation_alias="NVIDIA_BASE_URL",
    )
    nvidia_embed_model: str = Field(
        default="nvidia/nemotron-3.5-embed-1b",
        validation_alias="NVIDIA_EMBED_MODEL",
    )
    embed_dim: int = Field(default=2048, validation_alias="EMBED_DIM")
    embed_batch_size: int = Field(default=32, validation_alias="EMBED_BATCH_SIZE")
    embed_timeout_seconds: float = Field(default=60.0, validation_alias="EMBED_TIMEOUT_SECONDS")

    # --- Pinecone ---------------------------------------------------------
    pinecone_api_key: SecretStr | None = Field(default=None, validation_alias="PINECONE_API_KEY")
    pinecone_index_name: str = Field(default="mumbai-local-kb", validation_alias="PINECONE_INDEX_NAME")
    pinecone_namespace: str = Field(default="knowledge", validation_alias="PINECONE_NAMESPACE")
    pinecone_cloud: str = Field(default="aws", validation_alias="PINECONE_CLOUD")
    pinecone_region: str = Field(default="us-east-1", validation_alias="PINECONE_REGION")

    # --- Retrieval / ingestion -------------------------------------------
    knowledge_dir: Path = Field(
        default=PROJECT_ROOT / "data" / "knowledge",
        validation_alias="KNOWLEDGE_DIR",
    )
    chunk_size: int = Field(default=900, validation_alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=150, validation_alias="CHUNK_OVERLAP")
    top_k: int = Field(default=6, validation_alias="TOP_K")
    min_score: float = Field(default=0.0, validation_alias="MIN_SCORE")

    @field_validator(
        "google_api_key",
        "nvidia_api_key",
        "pinecone_api_key",
        mode="before",
    )
    @classmethod
    def _blank_secret_is_none(cls, value: object) -> object:
        # An empty line in .env (``GOOGLE_API_KEY=``) should behave like an
        # unset key so error messages stay accurate.
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def knowledge_path(self) -> Path:
        path = self.knowledge_dir
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def web_index(self) -> Path:
        return PROJECT_ROOT / "web" / "index.html"

    def require_google_key(self) -> str:
        if not self.google_api_key:
            raise MissingCredentialError(
                "GOOGLE_API_KEY is not set. Add it to .env to enable answer generation."
            )
        return self.google_api_key.get_secret_value()

    def require_nvidia_key(self) -> str:
        if not self.nvidia_api_key:
            raise MissingCredentialError(
                "NVIDIA_API_KEY is not set. Add it to .env to enable embeddings."
            )
        return self.nvidia_api_key.get_secret_value()

    def require_pinecone_key(self) -> str:
        if not self.pinecone_api_key:
            raise MissingCredentialError(
                "PINECONE_API_KEY is not set. Add it to .env to enable vector search."
            )
        return self.pinecone_api_key.get_secret_value()


@lru_cache
def get_settings() -> Settings:
    return Settings()

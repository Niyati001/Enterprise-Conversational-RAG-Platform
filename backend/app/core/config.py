from pathlib import Path
from typing import ClassVar

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    env_path: ClassVar[Path] = Path(__file__).parent.parent.parent.parent / ".env"
    model_config = SettingsConfigDict(env_file=env_path, extra="ignore")

    app_name: str = "Enterprise Regulatory Intelligence"
    app_env: str = "development"
    # Full connection string (for Neon/managed Postgres) - takes precedence if set
    database_url: str | None = None
    # Individual components (used if database_url not set)
    postgres_db: str = "regintel"
    postgres_user: str = "regintel_app"
    postgres_password: str = "change_this_local_password"
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    redis_host: str = "localhost"
    redis_port: int = 6379
    minio_endpoint: str = "http://localhost:9000"
    minio_root_user: str = "minioadmin"
    minio_root_password: str = "change_this_minio_password"
    minio_bucket: str = "regintel-documents"
    embedding_dim: int = 384
    embedding_provider: str = "local"
    llm_provider: str = "local"
    llm_provider: str = "local"  
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_base_url: str = ""  
    embedding_provider: str = "local" 
    embedding_dim: int = 384
    embedding_model: str = "text-embedding-3-small"
    embedding_api_key: str = "" 
    embedding_base_url: str = ""

    @property
    def effective_database_url(self) -> str:
        """Return the database URL, using DATABASE_URL if set, otherwise build from components."""
        if self.database_url:
            return self.database_url
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Enterprise Regulatory Intelligence"
    app_env: str = "development"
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

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
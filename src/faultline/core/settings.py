from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Defaults match docker-compose.yml. FAULTLINE_ variables or .env replace any of them."""

    model_config = SettingsConfigDict(env_prefix="FAULTLINE_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+asyncpg://faultline_app:faultline_app@127.0.0.1:5432/faultline"
    # Only for migrations and the command line. The API never uses it.
    owner_database_url: str = "postgresql+asyncpg://faultline:faultline@127.0.0.1:5432/faultline"

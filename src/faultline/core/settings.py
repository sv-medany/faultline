from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Defaults match docker-compose.yml. FAULTLINE_ variables or .env replace any of them."""

    model_config = SettingsConfigDict(
        env_prefix="FAULTLINE_", env_file=".env", env_parse_none_str="none", extra="ignore"
    )

    database_url: str = "postgresql://faultline_app:faultline_app@127.0.0.1:5432/faultline"
    # Only for migrations and the command line. The API never uses it.
    owner_database_url: str = "postgresql://faultline:faultline@127.0.0.1:5432/faultline"
    # The relay can reach the outbox and nothing else.
    relay_database_url: str = (
        "postgresql://faultline_relay:faultline_relay@127.0.0.1:5432/faultline"
    )
    # The workers can move documents along, one company at a time.
    worker_database_url: str = (
        "postgresql://faultline_worker:faultline_worker@127.0.0.1:5432/faultline"
    )
    # Uploads per company that are sent but not finished. Enough to keep the workers busy, and
    # low enough that nobody waits long behind another company. More workers need a higher limit.
    max_in_progress: int = 20
    rabbitmq_url: str = "amqp://faultline:faultline@127.0.0.1:5672/"
    # In the cloud, set these three to "none": AWS then supplies the address and a role's keys.
    s3_endpoint: str | None = "http://127.0.0.1:8333"
    s3_access_key: str | None = "faultline"
    s3_secret_key: str | None = "faultline-secret"
    s3_region: str = "us-east-1"
    s3_bucket: str = "documents"
    # Cloud buckets are created by whoever runs the infrastructure, not by the app.
    s3_create_bucket: bool = True
    max_upload_bytes: int = 25 * 1024 * 1024

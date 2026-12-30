import pytest

from faultline.core.settings import Settings


@pytest.fixture(autouse=True)
def no_env_file(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)


def test_the_defaults_point_at_the_local_stack(monkeypatch):
    monkeypatch.delenv("FAULTLINE_S3_ENDPOINT", raising=False)

    assert Settings().s3_endpoint == "http://127.0.0.1:8333"


def test_the_environment_can_hand_storage_over_to_aws(monkeypatch):
    for name in ("S3_ENDPOINT", "S3_ACCESS_KEY", "S3_SECRET_KEY"):
        monkeypatch.setenv(f"FAULTLINE_{name}", "none")

    settings = Settings()

    assert settings.s3_endpoint is None
    assert settings.s3_access_key is None
    assert settings.s3_secret_key is None

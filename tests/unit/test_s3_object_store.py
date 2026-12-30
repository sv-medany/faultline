import pytest

from faultline.core.settings import Settings
from faultline.storage.s3 import open_object_store


async def test_a_store_that_is_down_is_a_connection_error():
    # Nothing listens on port 9.
    settings = Settings(s3_endpoint="http://127.0.0.1:9", s3_create_bucket=False)

    async with open_object_store(settings) as store:
        with pytest.raises(ConnectionError):
            await store.get("a/b")
        with pytest.raises(ConnectionError):
            await store.put("a/b", b"hello", "text/plain")

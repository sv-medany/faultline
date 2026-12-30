from __future__ import annotations

from collections.abc import AsyncGenerator, Generator
from contextlib import asynccontextmanager, contextmanager
from typing import TYPE_CHECKING

from aiobotocore.config import AioConfig
from aiobotocore.session import get_session
from botocore.exceptions import ClientError, EndpointConnectionError, HTTPClientError

from faultline.core.settings import Settings
from faultline.storage.object_store import ObjectStore

if TYPE_CHECKING:
    # Only a development dependency.
    from types_aiobotocore_s3 import S3Client


@contextmanager
def outages_as_connection_errors() -> Generator[None]:
    """Whoever uses the store should not need to know the errors of this library."""
    try:
        yield
    except (EndpointConnectionError, HTTPClientError) as error:
        raise ConnectionError("The object store cannot be reached") from error
    except ClientError as error:
        # It answered, but is in trouble itself. A missing file has another status.
        if error.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0) >= 500:
            raise ConnectionError("The object store is in trouble") from error
        raise


class S3ObjectStore(ObjectStore):
    def __init__(self, client: S3Client, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        with outages_as_connection_errors():
            await self.client.put_object(
                Bucket=self.bucket, Key=key, Body=content, ContentType=content_type
            )

    async def get(self, key: str) -> bytes:
        with outages_as_connection_errors():
            response = await self.client.get_object(Bucket=self.bucket, Key=key)
            async with response["Body"] as body:
                return await body.read()

    async def create_bucket_if_missing(self) -> None:
        response = await self.client.list_buckets()
        if self.bucket not in {bucket.get("Name") for bucket in response["Buckets"]}:
            await self.client.create_bucket(Bucket=self.bucket)


@asynccontextmanager
async def open_object_store(settings: Settings) -> AsyncGenerator[S3ObjectStore]:
    async with get_session().create_client(
        "s3",
        endpoint_url=settings.s3_endpoint,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        config=AioConfig(
            connect_timeout=3,
            read_timeout=30,
            # Local servers have no DNS name per bucket. AWS does.
            s3={"addressing_style": "path" if settings.s3_endpoint else "auto"},
        ),
    ) as client:
        store = S3ObjectStore(client, settings.s3_bucket)
        if settings.s3_create_bucket:
            await store.create_bucket_if_missing()
        yield store

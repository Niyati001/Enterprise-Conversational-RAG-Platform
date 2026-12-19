import boto3
from botocore.client import BaseClient
from botocore.exceptions import ClientError

from app.core.config import settings


def get_s3_client() -> BaseClient:
    return boto3.client(
        "s3",
        endpoint_url=settings.minio_endpoint,
        aws_access_key_id=settings.minio_root_user,
        aws_secret_access_key=settings.minio_root_password,
        region_name="us-east-1",
    )


def ensure_bucket(bucket: str) -> None:
    client = get_s3_client()
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError:
        client.create_bucket(Bucket=bucket)


def put_object(key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
    client = get_s3_client()
    ensure_bucket(settings.minio_bucket)
    client.put_object(
        Bucket=settings.minio_bucket,
        Key=key,
        Body=data,
        ContentType=content_type,
    )


def get_object(key: str) -> bytes:
    client = get_s3_client()
    resp = client.get_object(Bucket=settings.minio_bucket, Key=key)
    body = resp["Body"]
    return body.read()  # type: ignore[no-any-return]
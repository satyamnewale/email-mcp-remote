
import os
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError


def _required_env(name: str) -> str:
    value = os.getenv(name)

    if not value or not value.strip():
        raise RuntimeError(
            f"Required environment variable is missing: {name}"
        )

    return value.strip()


def get_s3_region() -> str:
    return _required_env("AWS_REGION")


def get_s3_bucket() -> str:
    return _required_env("AWS_S3_BUCKET")


def get_s3_prefix() -> str:
    prefix = os.getenv("AWS_S3_PREFIX", "attachments/").strip()

    if not prefix:
        prefix = "attachments/"

    prefix = prefix.strip("/") + "/"

    if prefix.startswith("/") or ".." in prefix.split("/"):
        raise RuntimeError("Invalid AWS_S3_PREFIX.")

    return prefix


@lru_cache(maxsize=1)
def get_s3_client():
    """
    Create one reusable S3 client.

    Credentials are resolved by the AWS SDK credential chain:
    environment, shared profile, container credentials or IAM role.
    """

    region = get_s3_region()

    return boto3.client(
        "s3",
        region_name=region,
        config=Config(
            connect_timeout=5,
            read_timeout=30,
            retries={
                "max_attempts": 3,
                "mode": "standard",
            },
            s3={
                "addressing_style": "virtual",
            },
        ),
    )


def verify_s3_bucket() -> dict:
    """
    Verify that the configured bucket exists and is accessible.

    This does not create or modify the bucket.
    """

    client = get_s3_client()
    bucket = get_s3_bucket()

    try:
        response = client.head_bucket(Bucket=bucket)

        return {
            "available": True,
            "bucket": bucket,
            "region": get_s3_region(),
            "http_status": response.get(
                "ResponseMetadata", {}
            ).get("HTTPStatusCode"),
        }

    except (ClientError, BotoCoreError) as exc:
        raise RuntimeError(
            "Unable to access the configured S3 bucket. "
            "Check the bucket name, region and IAM permissions."
        ) from exc

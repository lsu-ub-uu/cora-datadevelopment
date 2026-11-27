import requests
import os
import xml.etree.ElementTree as ET
import logging
from cora_python_client import CoraClient
from requests_toolbelt.multipart.encoder import MultipartEncoder
from cora.context import Context
import time

logger = logging.getLogger(__name__)


def migrate_binary(
    binary_record: ET.Element,
    pid: str,
    file_name: str,
    cora_client: CoraClient,
    *,
    fedora_url: str | None,
):
    assert cora_client.auth_token is not None
    fedora_url = fedora_url if fedora_url is not None else os.environ.get("FEDORA_URL")
    if not fedora_url:
        raise ValueError("FEDORA_URL is required to migrate binaries")
    download_url = f"{fedora_url}/fedora/get/{pid}/{file_name}"
    start_migrate = time.perf_counter()
    logger.info(f"[PID {pid}] ⏳ Starting migrate file from Fedora: {download_url}")

    start_download = time.perf_counter()
    with requests.get(download_url) as download_response:
        download_response.raise_for_status()
        binary_data = download_response.content
    end_download = time.perf_counter()
    download_time = end_download - start_download
    file_size_mb = len(binary_data) / (1024 * 1024)

    multipart_data = MultipartEncoder(
        fields={
            "file": (
                file_name,
                binary_data,
                "application/octet-stream",
            )
        }
    )

    upload_url = _get_upload_url(binary_record)

    start_upload = time.perf_counter()
    with requests.post(
        upload_url,
        data=multipart_data,
        headers={
            "Authtoken": cora_client.auth_token,
            "Content-Type": multipart_data.content_type,
        },
    ) as upload_response:
        end_upload = time.perf_counter()
        upload_time = end_upload - start_upload

        if upload_response.status_code != 200:
            logger.info(f"[PID {pid}] Upload failed: {upload_response.text}")
            raise UploadError(
                f"Failed to upload binary file '{file_name}': {upload_response.status_code} - {upload_response.text}"
            )

    del multipart_data
    del binary_data

    end_migrate = time.perf_counter()
    migrate_time = end_migrate - start_migrate
    logger.info(
        f"[PID {pid}] 🥳 Migrated binary file '{download_url}' from Fedora in {migrate_time:.2f}s (⬇️{download_time:.2f}s, ⬆️{upload_time:.2f}s, 📦{file_size_mb:.2f}MB) "
    )


def _get_upload_url(binary_record: ET.Element) -> str:
    upload_action_link = binary_record.find("./actionLinks/upload")
    assert (
        upload_action_link is not None
    ), "Upload action link not found in binary record"

    upload_url = upload_action_link.findtext("./url")
    assert upload_url is not None, "Upload URL not found in action link"
    return upload_url


class UploadError(Exception):
    """Custom exception for upload errors."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

    def __str__(self):
        return f"UploadError: {self.message}"

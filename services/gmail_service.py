
from typing import Any
from urllib.parse import quote

from httpx import AsyncClient


def _path_id(value: str) -> str:
    """Encode a Gmail resource ID for use in a URL path."""

    if not value or not isinstance(value, str):
        raise ValueError("Gmail resource ID is required.")

    return quote(value, safe="")


async def list_messages(
    service: AsyncClient,
    query: str | None = None,
    max_results: int = 10,
    page_token: str | None = None,
    label_ids: list[str] | None = None,
) -> dict[str, Any]:

    params: dict[str, Any] = {
        "maxResults": max_results,
    }

    if query:
        params["q"] = query

    if page_token:
        params["pageToken"] = page_token

    if label_ids:
        params["labelIds"] = label_ids

    response = await service.get(
        "/users/me/messages",
        params=params,
    )

    response.raise_for_status()

    data = response.json()

    return {
        "messages": data.get("messages", []),
        "next_page_token": data.get("nextPageToken"),
        "result_size_estimate": data.get("resultSizeEstimate", 0),
    }


async def get_message(
    service: AsyncClient,
    message_id: str,
    format: str = "full",
) -> dict[str, Any]:

    response = await service.get(
        f"/users/me/messages/{_path_id(message_id)}",
        params={"format": format},
    )

    response.raise_for_status()

    return response.json()


async def get_thread(
    service: AsyncClient,
    thread_id: str,
    format: str = "full",
) -> dict[str, Any]:

    response = await service.get(
        f"/users/me/threads/{_path_id(thread_id)}",
        params={"format": format},
    )

    response.raise_for_status()

    return response.json()


async def get_attachment_data(
    service: AsyncClient,
    message_id: str,
    attachment_id: str,
) -> dict[str, Any]:

    response = await service.get(
        (
            f"/users/me/messages/{_path_id(message_id)}"
            f"/attachments/{_path_id(attachment_id)}"
        )
    )

    response.raise_for_status()

    return response.json()


from typing import Any

from httpx import AsyncClient


async def list_messages(
    service: AsyncClient,
    query: str | None = None,
    max_results: int = 10,
    page_token: str | None = None,
    label_ids: list[str] | None = None,
) -> dict[str, Any]:
    """List Gmail messages."""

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
    """Retrieve an individual Gmail message."""

    response = await service.get(
        f"/users/me/messages/{message_id}",
        params={"format": format},
    )

    response.raise_for_status()

    return response.json()


async def get_thread(
    service: AsyncClient,
    thread_id: str,
    format: str = "full",
) -> dict[str, Any]:
    """Retrieve a Gmail conversation/thread."""

    response = await service.get(
        f"/users/me/threads/{thread_id}",
        params={"format": format},
    )

    response.raise_for_status()

    return response.json()


async def get_attachment_data(
    service: AsyncClient,
    message_id: str,
    attachment_id: str,
) -> dict[str, Any]:
    """Retrieve attachment data from Gmail."""

    response = await service.get(
        f"/users/me/messages/{message_id}/attachments/{attachment_id}"
    )

    response.raise_for_status()

    return response.json()

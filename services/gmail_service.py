from typing import Any

async def list_messages(service, query=None, max_results=10, page_token=None, label_ids=None)-> dict[str, Any]:
    """List matching emails and return their IDs and thread IDs."""

    params : dict[str, Any] = {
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
        params = params,
    )

    response.raise_for_status()

    data = response.json()

    return {
        "messages": data.get("messages", []),
        "next_page_token": data.get("nextPageToken"),
        "resultSizeEstimate": data.get("resultSizeEstimate", 0),
    }


async def get_message(service, message_id, format="full") -> dict[str, Any]:
    response = await service.get(
        f"/users/messages/{message_id}",
        params ={"format": format}
    )

    response.raise_for_status()

    return response.json()


async def get_thread(service, thread_id, format="full") -> dict[str, Any]:

    response = await service.get(
            f"/users/messages/{thread_id}",
            params ={"format": format}
        )
    
    response.raise_for_status()
    
    return response.json()
    


async def get_attachment_data(service, message_id, attachment_id) -> dict[str, Any]:

    response = await service.get(
               f"/users/messages/{message_id}/attachments/{attachment_id}",
               params ={"format": format}
           )
       
    response.raise_for_status()
       
    return response.json()

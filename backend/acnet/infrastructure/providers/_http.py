"""Raw upstream call shared by the provider repositories. Never logs bodies or credentials."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from acnet.application.ports import ProviderUnavailable


@dataclass(frozen=True, slots=True)
class Reply:
    status: int
    body: Any  # parsed JSON, or None when the body is not JSON


async def send(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    json_body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
) -> Reply:
    """One round trip. A transport failure (timeout, refused, reset) is ProviderUnavailable."""
    try:
        response = await client.request(method, url, json=json_body, headers=headers)
    except httpx.HTTPError as exc:
        # Only the exception class: messages may echo the request, which holds the password.
        raise ProviderUnavailable(type(exc).__name__) from exc
    try:
        body: Any = response.json()
    except ValueError:
        body = None
    return Reply(status=response.status_code, body=body)

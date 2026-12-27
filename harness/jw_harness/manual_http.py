"""Standalone reporting boundary: standard library only, no tested-code imports."""

import http.client
import json
import ssl
from dataclasses import dataclass, field
from typing import cast
from urllib.parse import urlsplit

Object = dict[str, object]
REPOSITORY = "jiwonpapa/jwsoft-tiptap-editor"


def obj(value: object) -> Object:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError("Expected JSON object")
    return cast(Object, value)


def rows(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ValueError("Expected JSON array")
    return cast(list[object], value)


def text(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("Expected nonempty string")
    return value


def fetch(
    host: str,
    target: str,
    headers: dict[str, str],
    limit: int,
    method: str = "GET",
    body: bytes | None = None,
) -> tuple[int, dict[str, str], bytes]:
    connection = http.client.HTTPSConnection(host, timeout=30, context=ssl.create_default_context())
    try:
        connection.request(method, target, body=body, headers=headers)
        response = connection.getresponse()
        payload = response.read(limit + 1)
        if len(payload) > limit:
            raise ValueError("Reporting response exceeds the safe size limit")
        return (
            response.status,
            {key.lower(): value for key, value in response.getheaders()},
            payload,
        )
    finally:
        connection.close()


@dataclass(frozen=True)
class Client:
    token: str = field(repr=False)

    def call(self, endpoint: str, fields: Object | None = None) -> object:
        if not endpoint.startswith(f"repos/{REPOSITORY}/") or "\n" in endpoint:
            raise ValueError("Reporting API is confined to this repository")
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "jw-editor-manual-validation",
        }
        body = None if fields is None else json.dumps(fields).encode()
        if body is not None:
            headers["Content-Type"] = "application/json"
        status, _, payload = fetch(
            "api.github.com",
            f"/{endpoint}",
            headers,
            4 * 1024 * 1024,
            "GET" if fields is None else "POST",
            body,
        )
        if status not in (200, 201):
            raise ValueError(f"Reporting API rejected the request: HTTP {status}")
        value: object = json.loads(payload)
        return value

    def artifact(self, identifier: int) -> bytes:
        if identifier <= 0:
            raise ValueError("Invalid artifact ID")
        endpoint = f"/repos/{REPOSITORY}/actions/artifacts/{identifier}/zip"
        status, headers, _ = fetch(
            "api.github.com",
            endpoint,
            {"Authorization": f"Bearer {self.token}", "User-Agent": "jw-editor-manual-validation"},
            1024,
        )
        if status != 302:
            raise ValueError("Expected an authenticated artifact download redirect")
        url = urlsplit(text(headers.get("location")))
        if (
            url.scheme != "https"
            or url.username
            or url.password
            or url.port not in (None, 443)
            or not url.hostname
            or not url.hostname.endswith(
                (".blob.core.windows.net", ".actions.githubusercontent.com")
            )
        ):
            raise ValueError("Unapproved artifact download host")
        target = url.path + (f"?{url.query}" if url.query else "")
        # A fresh, unauthenticated request prevents the API token crossing the redirect.
        status, _, payload = fetch(
            url.hostname, target, {"User-Agent": "jw-editor-manual-validation"}, 64 * 1024 * 1024
        )
        if status != 200:
            raise ValueError("Artifact download failed")
        return payload

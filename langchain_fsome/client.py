"""Small HTTP client for the FSOME API v2."""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

BASE_URL = "https://fsome.com"
MAX_RETRIES = 2
MAX_WAIT_SECONDS = 30
_HIDDEN = {"logo_url", "gender", "email_score", "source"}


class FSOMEError(Exception):
    """FSOME refused or could not answer a request. The text can be shown to a user."""

    def __init__(self, message: str, status: int = 0, code: str = "") -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def _error(res: httpx.Response) -> FSOMEError:
    try:
        body = res.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    if res.status_code == 401:
        message = "FSOME refused the API key. Make a new one at https://fsome.com/my-account#api-keys."
    else:
        message = str(body.get("detail") or body.get("title") or f"FSOME answered with status {res.status_code}.")
    if res.status_code == 429 and res.headers.get("retry-after"):
        message += f" Try again in {res.headers['retry-after']} seconds."
    return FSOMEError(message, res.status_code, str(body.get("error") or ""))


def _wait(res: httpx.Response, attempt: int) -> float | None:
    """Seconds to wait before the next try, or None when the answer is final."""
    if res.status_code != 429 or attempt >= MAX_RETRIES:
        return None
    try:
        seconds = float(res.headers.get("retry-after") or 2**attempt)
    except ValueError:
        seconds = float(2**attempt)
    return seconds if seconds <= MAX_WAIT_SECONDS else None


def compact(value: Any) -> Any:
    """Drops empty and internal fields, so an agent reads fewer tokens."""
    if isinstance(value, dict):
        return {k: compact(v) for k, v in value.items() if k not in _HIDDEN and v is not None and v != ""}
    if isinstance(value, list):
        return [compact(v) for v in value]
    return value


class FSOMEClient:
    """Calls the FSOME API v2, in a sync and an async version."""

    def __init__(self, api_key: str, *, base_url: str = BASE_URL, client_name: str = "langchain", timeout: float = 60.0) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("A FSOME API key is needed: pass api_key, or set FSOME_API_KEY. Keys: https://fsome.com/my-account#api-keys")
        self._options: dict[str, Any] = {
            "base_url": base_url.rstrip("/"),
            "timeout": timeout,
            "headers": {"Authorization": f"Bearer {api_key.strip()}", "X-FSOME-Client": client_name, "Accept": "application/json"},
        }

    def __repr__(self) -> str:  # never shows the key
        return f"FSOMEClient({self._options['base_url']!r})"

    @staticmethod
    def _finish(res: httpx.Response) -> dict[str, Any]:
        if not res.is_success:
            raise _error(res)
        return compact(res.json())

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        with httpx.Client(**self._options) as http:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    res = http.request(method, path, json=body)
                except httpx.HTTPError as e:
                    raise FSOMEError("FSOME could not be reached. Try again.") from e
                seconds = _wait(res, attempt)
                if seconds is None:
                    break
                time.sleep(seconds)
        return self._finish(res)

    async def arequest(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        async with httpx.AsyncClient(**self._options) as http:
            for attempt in range(MAX_RETRIES + 1):
                try:
                    res = await http.request(method, path, json=body)
                except httpx.HTTPError as e:
                    raise FSOMEError("FSOME could not be reached. Try again.") from e
                seconds = _wait(res, attempt)
                if seconds is None:
                    break
                await asyncio.sleep(seconds)
        return self._finish(res)

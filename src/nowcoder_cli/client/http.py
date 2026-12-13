"""HTTP transport built on curl_cffi.

curl_cffi's Chrome impersonation is required to pass Aliyun WAF on
gw-c.nowcoder.com; plain httpx/requests are challenged even with valid cookies.
"""

from __future__ import annotations

from typing import Any

from ..config import Config
from ..errors import (
    AuthInvalidError,
    ChallengeDetectedError,
    RateLimitedError,
    UpstreamError,
)

WAF_MARKERS = ("aliyun_waf_aa", "aliyunCaptcha", "aliyun_waf_bb")
BASE_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Origin": "https://www.nowcoder.com",
    "Referer": "https://www.nowcoder.com/",
}


class HttpClient:
    """Thin, injectable HTTP gateway returning parsed JSON dicts."""

    def __init__(self, config: Config, t_cookie: str | None = None):
        self.config = config
        self.t_cookie = t_cookie

    def _cookies(self) -> dict[str, str] | None:
        return {"t": self.t_cookie} if self.t_cookie else None

    def request_json(
        self,
        method: str,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
        auth: bool = False,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        # curl_cffi 为原生扩展，导入较慢；仅在实际发请求时才加载。
        from curl_cffi import requests as creq

        cookies = self._cookies() if auth else None
        try:
            response = creq.request(
                method,
                url,
                json=json_body,
                headers=BASE_HEADERS,
                cookies=cookies,
                impersonate=self.config.impersonate_profile,
                timeout=timeout or self.config.timeout_seconds,
            )
        except Exception as exc:
            raise UpstreamError(f"Network request failed: {type(exc).__name__}: {exc}") from exc

        text = response.text
        if response.status_code == 429:
            raise RateLimitedError("Nowcoder rate-limited the request (HTTP 429)")
        if any(marker.lower() in text.lower() for marker in WAF_MARKERS):
            raise ChallengeDetectedError(
                "Nowcoder returned an anti-bot challenge page. Please retry later "
                "or re-run `nowcoder auth login --with-cookie`."
            )
        if response.status_code in (401, 403):
            if auth:
                raise AuthInvalidError("Nowcoder rejected the session cookie (HTTP 401/403)")
            raise UpstreamError(f"Nowcoder returned HTTP {response.status_code}")

        try:
            payload = response.json()
        except Exception as exc:
            raise UpstreamError(
                f"Expected JSON from Nowcoder but got {response.headers.get('content-type')}"
            ) from exc

        if not isinstance(payload, dict):
            raise UpstreamError("Nowcoder returned a malformed JSON payload")

        success = payload.get("success")
        code = payload.get("code")
        message = str(payload.get("msg") or payload.get("message") or "unknown error")
        if success is False or (isinstance(code, int) and code != 0):
            if code == 999 or "登录" in message or "login" in message.lower():
                raise AuthInvalidError(f"Nowcoder requires a valid login: {message}")
            raise UpstreamError(f"Nowcoder API error: {message} (code={code})")
        return payload

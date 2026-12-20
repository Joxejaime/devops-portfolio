"""Real models through Amazon Bedrock's Converse API, for example Claude as the primary and Amazon Nova as the fallback.

Standard library only, like the rest of the gateway, so requests are signed here (AWS Signature Version 4) instead of by
an SDK. Credentials come from the usual AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY and AWS_SESSION_TOKEN variables; ECS or
EKS role credentials are not supported. A service that can take a dependency should use boto3 or the Anthropic SDK.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from urllib.parse import quote

from .providers import Completion, FaultConfig, ProviderError, ProviderRejected, ProviderTimeout

RETRYABLE_STATUS = {408, 424, 429, 500, 502, 503, 504}


def sign(
    method: str, host: str, path: str, body: bytes, *, region: str, service: str, env: Mapping[str, str], now: datetime
) -> dict[str, str]:
    """Headers for one request. ``path`` is already URL-encoded; SigV4 encodes it once more for every service but S3."""
    stamp, day = now.strftime("%Y%m%dT%H%M%SZ"), now.strftime("%Y%m%d")
    headers = {"host": host, "x-amz-date": stamp}
    if token := env.get("AWS_SESSION_TOKEN"):
        headers["x-amz-security-token"] = token
    names = ";".join(sorted(headers))
    canonical = "\n".join(
        [method, quote(path, safe="/"), "", *(f"{k}:{headers[k]}" for k in sorted(headers)), "", names]
        + [hashlib.sha256(body).hexdigest()]
    )
    scope = f"{day}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", stamp, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    key = f"AWS4{env['AWS_SECRET_ACCESS_KEY']}".encode()
    for part in (day, region, service, "aws4_request"):
        key = hmac.new(key, part.encode(), hashlib.sha256).digest()
    signature = hmac.new(key, to_sign.encode(), hashlib.sha256).hexdigest()
    credential = f"{env['AWS_ACCESS_KEY_ID']}/{scope}"
    headers["authorization"] = f"AWS4-HMAC-SHA256 Credential={credential}, SignedHeaders={names}, Signature={signature}"
    return headers


class BedrockProvider:
    def __init__(
        self,
        name: str,
        model: str,
        region: str,
        faults: FaultConfig | None = None,
        env: Mapping[str, str] | None = None,
        opener: Callable = urllib.request.urlopen,
    ) -> None:
        self.name = name
        self.model = model
        self.region = region
        self.faults = faults or FaultConfig()
        self._env = os.environ if env is None else env
        self._open = opener
        missing = [k for k in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY") if not self._env.get(k)]
        if missing:
            raise ValueError(f"{name}: {model} needs {' and '.join(missing)}")

    def complete(self, prompt: str, max_tokens: int, timeout: float) -> Completion:
        if self.faults.snapshot()["error_rate"] >= 1.0:  # lets the lab cut a real provider off; no partial faults here
            raise ProviderError(f"{self.name}: simulated outage")
        host = f"bedrock-runtime.{self.region}.amazonaws.com"
        path = f"/model/{quote(self.model, safe='')}/converse"
        body = json.dumps(
            {
                "messages": [{"role": "user", "content": [{"text": prompt}]}],
                "inferenceConfig": {"maxTokens": max_tokens},
            }
        ).encode()
        headers = sign(
            "POST", host, path, body, region=self.region, service="bedrock", env=self._env, now=datetime.now(UTC)
        )
        del headers["host"]  # urllib sends it
        request = urllib.request.Request(  # noqa: S310 - fixed https host
            f"https://{host}{path}", data=body, headers={**headers, "content-type": "application/json"}, method="POST"
        )
        try:
            with self._open(request, timeout=timeout) as response:
                answer = json.loads(response.read())
        except urllib.error.HTTPError as exc:
            exc.close()
            if exc.code == 400:
                raise ProviderRejected(f"{self.name}: the provider refused the request") from None
            # 401, 403 and 404 will not fix themselves in this request, but they do mean the provider is unusable,
            # so they count against its circuit and the fallback answers.
            raise ProviderError(f"{self.name}: upstream {exc.code}", retryable=exc.code in RETRYABLE_STATUS) from None
        except TimeoutError:
            raise ProviderTimeout(f"{self.name}: no response within {timeout:.2f}s") from None
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, TimeoutError):
                raise ProviderTimeout(f"{self.name}: no response within {timeout:.2f}s") from None
            raise ProviderError(f"{self.name}: connection failed") from None
        except (OSError, ValueError):
            raise ProviderError(f"{self.name}: unreadable response") from None
        content = answer.get("output", {}).get("message", {}).get("content", [])
        text = "".join(block.get("text", "") for block in content)
        if not text:
            raise ProviderRejected(f"{self.name}: no text in the answer (stop reason {answer.get('stopReason')})")
        usage = answer.get("usage", {})
        return Completion(text, usage.get("inputTokens", 0), usage.get("outputTokens", 0), self.name)

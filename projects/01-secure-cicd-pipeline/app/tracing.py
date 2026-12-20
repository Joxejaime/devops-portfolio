"""Distributed tracing without a dependency: W3C trace context in, OTLP/HTTP JSON out.

This is a small hand-written exporter, not the OpenTelemetry SDK. It speaks the same wire formats, so any
OTLP collector accepts its spans, and the container image keeps zero third-party packages.

Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set. Exporting happens on a background thread with a bounded
queue: a slow or missing collector drops spans and never slows a request down.
"""

from __future__ import annotations

import json
import os
import queue
import re
import threading
import time
import urllib.request

SERVER, CLIENT, INTERNAL = 2, 3, 1  # OTLP span kinds
TRACEPARENT = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")


def parse_traceparent(header: str | None) -> tuple[str, str, bool] | None:
    """(trace id, parent span id, sampled), or None when the header is missing or malformed."""
    match = TRACEPARENT.match(header or "")
    if not match or set(match[1]) == {"0"} or set(match[2]) == {"0"}:
        return None
    return match[1], match[2], bool(int(match[3], 16) & 1)


def _attribute(key: str, value: object) -> dict:
    if isinstance(value, int) and not isinstance(value, bool):
        return {"key": key, "value": {"intValue": str(value)}}
    return {"key": key, "value": {"stringValue": str(value)}}


class Span:
    def __init__(self, tracer: Tracer, name: str, kind: int, parent: tuple[str, str, bool] | None) -> None:
        self.tracer, self.name, self.kind = tracer, name, kind
        self.trace_id = parent[0] if parent else os.urandom(16).hex()
        self.parent_id = parent[1] if parent else ""
        self.sampled = parent[2] if parent else True
        self.span_id = os.urandom(8).hex()
        self.attributes: dict[str, object] = {}
        self.error = False
        self.start_ns = time.time_ns()

    @property
    def context(self) -> tuple[str, str, bool]:
        return self.trace_id, self.span_id, self.sampled

    @property
    def traceparent(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-{'01' if self.sampled else '00'}"

    def end(self) -> None:
        if not (self.sampled and self.tracer.enabled):
            return
        span = {
            "traceId": self.trace_id,
            "spanId": self.span_id,
            "name": self.name,
            "kind": self.kind,
            "startTimeUnixNano": str(self.start_ns),
            "endTimeUnixNano": str(time.time_ns()),
            "attributes": [_attribute(k, v) for k, v in self.attributes.items()],
            "status": {"code": 2} if self.error else {},
        }
        if self.parent_id:
            span["parentSpanId"] = self.parent_id
        self.tracer.submit(span)


class Tracer:
    def __init__(self, service: str, endpoint: str = "", max_queue: int = 2048, interval: float = 1.0) -> None:
        self.service, self.interval = service, interval
        self.url = endpoint.rstrip("/") + "/v1/traces" if endpoint else ""
        self.dropped = 0
        self._queue: queue.Queue[dict] = queue.Queue(max_queue)
        if self.enabled:
            threading.Thread(target=self._run, daemon=True).start()

    @classmethod
    def from_env(cls, default_service: str) -> Tracer:
        return cls(
            os.environ.get("OTEL_SERVICE_NAME", default_service), os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")
        )

    @property
    def enabled(self) -> bool:
        return bool(self.url)

    def start(self, name: str, kind: int = INTERNAL, parent: tuple[str, str, bool] | None = None) -> Span:
        return Span(self, name, kind, parent)

    def submit(self, span: dict) -> None:
        try:
            self._queue.put_nowait(span)
        except queue.Full:
            self.dropped += 1

    def payload(self, spans: list[dict]) -> dict:
        resource = {"attributes": [_attribute("service.name", self.service)]}
        return {
            "resourceSpans": [
                {"resource": resource, "scopeSpans": [{"scope": {"name": "release-tracker.tracing"}, "spans": spans}]}
            ]
        }

    def _run(self) -> None:
        while True:
            time.sleep(self.interval)
            batch = []
            while len(batch) < 512:
                try:
                    batch.append(self._queue.get_nowait())
                except queue.Empty:
                    break
            if batch:
                self._export(batch)

    def _export(self, batch: list[dict]) -> None:
        request = urllib.request.Request(  # noqa: S310 - operator-supplied collector URL
            self.url, data=json.dumps(self.payload(batch)).encode(), headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=3):  # noqa: S310
                pass
        except OSError:  # URLError and timeouts included: telemetry must never break the service
            self.dropped += len(batch)

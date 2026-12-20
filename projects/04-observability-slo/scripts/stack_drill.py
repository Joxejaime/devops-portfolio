#!/usr/bin/env python3
"""End-to-end drill against the running compose stack (stdlib only).

Run it after `docker compose up -d --build` from projects/04-observability-slo. It checks, in order:

  1. Prometheus is ready and scraping the app.
  2. Grafana is healthy, provisioned the dashboard, and every panel query runs through Grafana's own
     datasource path without error. The panels that must show data after a quiet healthy minute do.
  3. Nothing is firing while traffic is healthy.
  4. After the load generator is switched to 50% errors, AvailabilityFastBurn fires in Prometheus, the
     Alertmanager pager route delivers it to the webhook sink, and the dashboard's "Firing alerts" panel shows it.
  5. From the alert to the cause: Loki returns a failed request's log line through Grafana, the trace id on that line
     opens in Tempo, and the trace joins the load generator's span to the service's failed span. The log line must also
     carry the same span id as the service's span, so the two signals describe the same request.

Environment: GRAFANA_ADMIN_PASSWORD (required). Writes a Markdown result table to $GITHUB_STEP_SUMMARY if set.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

PROM = "http://127.0.0.1:9090"
GRAFANA = "http://127.0.0.1:3000"
DASHBOARD_UID = "release-tracker-slo"
ALERT = "AvailabilityFastBurn"
FAILED_LOGS = '{service_name="release-tracker"} | status >= 500'
# Panels that must return at least one series after a minute or two of healthy traffic.
MUST_HAVE_DATA = {"Availability SLI (1h)", "Error-budget burn rate (1h)", "Request rate by route and status"}
HEALTHY_SECONDS = 120
AUTH = f"admin:{os.environ.get('GRAFANA_ADMIN_PASSWORD', '')}"

results: list[tuple[str, str]] = []
started = time.monotonic()


def note(step: str, detail: str) -> None:
    results.append((step, detail))
    print(f"[{time.monotonic() - started:6.0f}s] {step}: {detail}", flush=True)


def fail(step: str, detail: str) -> None:
    note(step, f"FAILED: {detail}")
    finish()
    sys.exit(1)


def request(url: str, *, body: dict | None = None, auth: str | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")  # noqa: S310
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if auth:
        req.add_header("Authorization", "Basic " + base64.b64encode(auth.encode()).decode())
    with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310
        return resp.read()


def get_json(url: str, **kw) -> dict:
    return json.loads(request(url, **kw))


def wait_for(label: str, check, timeout: float, every: float = 5.0):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            value = check()
            if value:
                return value
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError, KeyError) as err:
            last = err
        time.sleep(every)
    fail(label, f"not true after {timeout:.0f}s (last error: {last})")


def finish() -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as out:
        out.write("### Compose stack drill\n\n| Step | Result |\n|---|---|\n")
        for step, detail in results:
            out.write(f"| {step} | {detail} |\n")


def series_count(reply: dict, ref: str) -> int:
    frames = reply["results"][ref].get("frames", [])
    return sum(1 for f in frames if f.get("data", {}).get("values") and f["data"]["values"][0])


def is_logs(target: dict) -> bool:
    return target["datasource"]["type"] == "loki"


def failed_request_log() -> dict | None:
    """Newest failed request in Loki, read through Grafana's datasource proxy."""
    now = time.time_ns()
    query = urllib.parse.urlencode(
        {"query": FAILED_LOGS, "start": now - 120 * 10**9, "end": now - 5 * 10**9, "limit": 1, "direction": "backward"}
    )
    reply = get_json(f"{GRAFANA}/api/datasources/proxy/uid/loki/loki/api/v1/query_range?{query}", auth=AUTH)
    streams = reply["data"]["result"]
    return streams[0] if streams else None


def trace_spans(trace_id: str) -> dict[str, list[dict]]:
    """Spans of one trace by service name, read from Tempo through Grafana's datasource proxy."""
    reply = get_json(f"{GRAFANA}/api/datasources/proxy/uid/tempo/api/traces/{trace_id}", auth=AUTH)
    services: dict[str, list[dict]] = {}
    for batch in reply.get("batches", []):
        names = [a["value"]["stringValue"] for a in batch["resource"]["attributes"] if a["key"] == "service.name"]
        for scope in batch["scopeSpans"]:
            services.setdefault(names[0], []).extend(scope["spans"])
    return services


def span_hex(value: str) -> str:
    """Tempo's JSON carries ids as base64; logs and headers carry hex."""
    return base64.b64decode(value).hex()


def follow_log_to_trace() -> None:
    entry = wait_for("Failed request in Loki", failed_request_log, 90)
    labels = entry["stream"]
    trace_id, span_id = labels["trace_id"], labels["span_id"]
    note("Failed request in Loki", f"route {labels['route']}, status {labels['status']}, trace {trace_id}")

    def complete() -> dict | None:
        spans = trace_spans(trace_id)
        return spans if {"loadgen", "release-tracker"} <= set(spans) else None

    spans = wait_for("Trace in Tempo", complete, 60)
    client, server = spans["loadgen"][0], spans["release-tracker"][0]
    if server.get("parentSpanId") != client["spanId"]:
        fail("Trace in Tempo", "the service's span is not a child of the caller's span")
    if server.get("status", {}).get("code") != "STATUS_CODE_ERROR":
        fail("Trace in Tempo", f"the failed request's span is not marked as an error: {server.get('status')}")
    if span_hex(server["spanId"]) != span_id:
        fail("Log and trace agree", f"log line has span {span_id}, the trace has {span_hex(server['spanId'])}")
    millis = (int(server["endTimeUnixNano"]) - int(server["startTimeUnixNano"])) / 1e6
    note("Same request in Tempo", f"loadgen -> release-tracker, marked as an error, {millis:.1f} ms in the service")


def grafana_query(auth: str, target: dict) -> dict:
    query = {
        "refId": target["refId"],
        "datasource": target["datasource"],
        "expr": target["expr"],
        # Log queries are ranges; metric panels are checked at one instant.
        **({"queryType": "range", "maxLines": 20} if is_logs(target) else {"instant": True, "range": False}),
        "intervalMs": 15000,
        "maxDataPoints": 500,
    }
    return get_json(f"{GRAFANA}/api/ds/query", body={"queries": [query], "from": "now-1h", "to": "now"}, auth=auth)


def main() -> None:
    if not os.environ.get("GRAFANA_ADMIN_PASSWORD"):
        sys.exit("GRAFANA_ADMIN_PASSWORD is required")
    auth = AUTH

    # 1. Prometheus
    wait_for("Prometheus ready", lambda: b"Ready" in request(f"{PROM}/-/ready"), 180)
    wait_for(
        "App scraped",
        lambda: any(
            t["labels"].get("job") == "release-tracker" and t["health"] == "up"
            for t in get_json(f"{PROM}/api/v1/targets")["data"]["activeTargets"]
        ),
        120,
    )
    note("Prometheus", "ready, release-tracker target is up")

    # 2. Grafana, after a stretch of healthy traffic so rates and recording rules have data
    wait_for("Grafana healthy", lambda: get_json(f"{GRAFANA}/api/health").get("database") == "ok", 180)
    note("Grafana", "health endpoint reports database ok")
    time.sleep(HEALTHY_SECONDS)
    dash = get_json(f"{GRAFANA}/api/dashboards/uid/{DASHBOARD_UID}", auth=auth)["dashboard"]
    note("Dashboard", f"provisioned: {dash['title']!r}, {len(dash['panels'])} panels")
    for panel in dash["panels"]:
        with_data = 0
        for target in panel.get("targets", []):
            reply = grafana_query(auth, target)
            result = reply["results"][target["refId"]]
            if result.get("error") or result.get("status", 200) != 200:
                fail(f"Panel {panel['title']!r}", f"query {target['refId']} errored: {result.get('error')}")
            with_data += series_count(reply, target["refId"])
        if panel["title"] in MUST_HAVE_DATA and with_data == 0:
            fail(f"Panel {panel['title']!r}", "no data after healthy traffic")
        note(f"Panel {panel['title']!r}", f"queries ran through Grafana, {with_data} series with data")

    # 3. Quiet while healthy
    firing = [a for a in get_json(f"{PROM}/api/v1/alerts")["data"]["alerts"] if a["state"] == "firing"]
    if firing:
        fail(
            "Healthy baseline", "alerts firing before any fault: " + ", ".join(a["labels"]["alertname"] for a in firing)
        )
    note("Healthy baseline", "no alerts firing")

    # 4. Inject faults and follow the alert end to end
    subprocess.run(
        ["docker", "compose", "up", "-d", "--force-recreate", "loadgen"],  # noqa: S607
        env={**os.environ, "ERROR_RATE": "0.5"},
        check=True,
    )
    injected = time.monotonic()
    note("Fault injected", "load generator now answers 50% of requests with HTTP 500")

    def prometheus_firing() -> bool:
        alerts = get_json(f"{PROM}/api/v1/alerts")["data"]["alerts"]
        return any(a["labels"]["alertname"] == ALERT and a["state"] == "firing" for a in alerts)

    wait_for(f"{ALERT} firing in Prometheus", prometheus_firing, 720, every=10)
    note(f"{ALERT} firing in Prometheus", f"{time.monotonic() - injected:.0f}s after the fault")

    def delivered() -> bool:
        logs = subprocess.run(
            ["docker", "compose", "logs", "--no-color", "webhook-sink"],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        for line in logs.splitlines():
            start = line.find("{")
            if start < 0:
                continue
            try:
                entry = json.loads(line[start:])
            except json.JSONDecodeError:
                continue
            if entry.get("alertname") == ALERT and entry.get("status") == "firing" and entry.get("receiver") == "pager":
                return True
        return False

    wait_for("Alert delivered to the pager receiver", delivered, 180, every=5)
    note(
        "Alert delivered",
        f"webhook sink received {ALERT} on the pager route {time.monotonic() - injected:.0f}s after the fault",
    )

    firing_panel = next(p for p in dash["panels"] if p["title"] == "Firing alerts")
    panel_reply = grafana_query(auth, firing_panel["targets"][0])
    if ALERT not in json.dumps(panel_reply):
        fail("Dashboard 'Firing alerts' panel", f"{ALERT} not shown")
    note("Dashboard 'Firing alerts' panel", f"shows {ALERT}")

    # 5. From the alert to one failed request and its trace
    logs_panel = next(p for p in dash["panels"] if is_logs(p["targets"][0]))
    if series_count(grafana_query(auth, logs_panel["targets"][0]), "A") == 0:
        fail(f"Panel {logs_panel['title']!r}", "no log lines while requests are failing")
    note(f"Panel {logs_panel['title']!r}", "shows the failing requests")
    follow_log_to_trace()

    finish()


if __name__ == "__main__":
    main()

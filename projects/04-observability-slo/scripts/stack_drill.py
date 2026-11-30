#!/usr/bin/env python3
"""End-to-end drill against the running compose stack (stdlib only).

Run it after `docker compose up -d --build` from projects/04-observability-slo. It checks, in order:

  1. Prometheus is ready and scraping the app.
  2. Grafana is healthy, provisioned the dashboard, and every panel query runs through Grafana's own
     datasource path without error. The panels that must show data after a quiet healthy minute do.
  3. Nothing is firing while traffic is healthy.
  4. After the load generator is switched to 50% errors, AvailabilityFastBurn fires in Prometheus, the
     Alertmanager pager route delivers it to the webhook sink, and the dashboard's "Firing alerts" panel shows it.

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
# Panels that must return at least one series after a minute or two of healthy traffic.
MUST_HAVE_DATA = {"Availability SLI (1h)", "Error-budget burn rate (1h)", "Request rate by route and status"}
HEALTHY_SECONDS = 120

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


def grafana_query(auth: str, target: dict) -> dict:
    query = {
        "refId": target["refId"],
        "datasource": target["datasource"],
        "expr": target["expr"],
        "instant": True,
        "range": False,
        "intervalMs": 15000,
        "maxDataPoints": 500,
    }
    return get_json(f"{GRAFANA}/api/ds/query", body={"queries": [query], "from": "now-1h", "to": "now"}, auth=auth)


def main() -> None:
    password = os.environ.get("GRAFANA_ADMIN_PASSWORD")
    if not password:
        sys.exit("GRAFANA_ADMIN_PASSWORD is required")
    auth = f"admin:{password}"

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

    finish()


if __name__ == "__main__":
    main()

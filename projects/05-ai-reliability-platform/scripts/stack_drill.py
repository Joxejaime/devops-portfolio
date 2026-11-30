#!/usr/bin/env python3
"""End-to-end drill against the running compose stack (stdlib only).

Run it after `docker compose up -d --build` from projects/05-ai-reliability-platform. It checks:

  1. The gateway is ready, Prometheus scrapes it and Grafana is healthy.
  2. A healthy baseline answers every request, and every dashboard panel query runs through Grafana.
  3. With the primary provider failing 100% of calls, the gateway keeps answering through the fallback, the circuit
     opens, PrimaryProviderCircuitOpen fires in Prometheus and the dashboard's circuit panel shows it open.
  4. After the fault is cleared the circuit closes again and the alert resolves.

Writes a Markdown result table to $GITHUB_STEP_SUMMARY if set.
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

GATEWAY = "http://127.0.0.1:8080"
PROM = "http://127.0.0.1:9090"
GRAFANA = "http://127.0.0.1:3000"
GRAFANA_AUTH = "admin:admin"  # the compose file's lab-only credentials
ADMIN_TOKEN = "lab-only-token"  # noqa: S105  (the compose file's lab-only value)
DASHBOARD_UID = "ai-gateway-overview"
ALERT = "PrimaryProviderCircuitOpen"
HERE = os.path.dirname(os.path.abspath(__file__))
LOADGEN = os.path.join(HERE, "..", "loadtest", "loadgen.py")

results: list[tuple[str, str]] = []
started = time.monotonic()


def note(step: str, detail: str) -> None:
    results.append((step, detail))
    print(f"[{time.monotonic() - started:6.0f}s] {step}: {detail}", flush=True)


def finish() -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as out:
        out.write("### AI gateway compose stack drill\n\n| Step | Result |\n|---|---|\n")
        for step, detail in results:
            out.write(f"| {step} | {detail} |\n")


def fail(step: str, detail: str) -> None:
    note(step, f"FAILED: {detail}")
    finish()
    sys.exit(1)


def request(url: str, *, body: dict | None = None, headers: dict | None = None, auth: str | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")  # noqa: S310
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for key, value in (headers or {}).items():
        req.add_header(key, value)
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


def fault(payload: dict) -> None:
    request(f"{GATEWAY}/admin/faults", body=payload, headers={"X-Admin-Token": ADMIN_TOKEN})


def start_load(seconds: int) -> subprocess.Popen:
    return subprocess.Popen(  # noqa: S603
        [sys.executable, "-I", LOADGEN, "--url", GATEWAY, "--rps", "15", "--duration", str(seconds)],
        stdout=subprocess.PIPE,
        text=True,
    )


def success_ratio(proc: subprocess.Popen) -> float:
    output = proc.communicate()[0]
    print(output, flush=True)
    match = re.search(r"success_ratio=([0-9.]+)", output)
    if not match:
        fail("Load generator", "no success_ratio in its output")
    return float(match.group(1))


def prom_value(query: str) -> float | None:
    result = get_json(f"{PROM}/api/v1/query?query={urllib.parse.quote(query)}")["data"]["result"]
    return float(result[0]["value"][1]) if result else None


def alert_state(name: str) -> str:
    alerts = get_json(f"{PROM}/api/v1/alerts")["data"]["alerts"]
    states = [a["state"] for a in alerts if a["labels"]["alertname"] == name]
    return "firing" if "firing" in states else (states[0] if states else "inactive")


def grafana_query(target: dict) -> dict:
    query = {
        "refId": target["refId"],
        "datasource": target.get("datasource") or {"type": "prometheus", "uid": "prometheus"},
        "expr": target["expr"],
        "instant": True,
        "range": False,
        "intervalMs": 15000,
        "maxDataPoints": 500,
    }
    body = {"queries": [query], "from": "now-1h", "to": "now"}
    return get_json(f"{GRAFANA}/api/ds/query", body=body, auth=GRAFANA_AUTH)


def series_values(reply: dict, ref: str) -> list[float]:
    values: list[float] = []
    for frame in reply["results"][ref].get("frames", []):
        columns = frame.get("data", {}).get("values", [])
        if len(columns) > 1:
            values.extend(float(v) for v in columns[1] if v is not None)
    return values


def check_panels(dash: dict, must_have_data: set[str]) -> None:
    for panel in dash["panels"]:
        found = 0
        for target in panel.get("targets", []):
            reply = grafana_query(target)
            result = reply["results"][target["refId"]]
            if result.get("error") or result.get("status", 200) != 200:
                fail(f"Panel {panel['title']!r}", f"query errored: {result.get('error')}")
            found += len(series_values(reply, target["refId"]))
        if panel["title"] in must_have_data and found == 0:
            fail(f"Panel {panel['title']!r}", "no data")
        note(f"Panel {panel['title']!r}", f"query ran through Grafana, {found} values")


def main() -> None:
    # 1. Everything up
    wait_for("Gateway ready", lambda: get_json(f"{GATEWAY}/readyz").get("status") == "ready", 120)
    wait_for("Prometheus ready", lambda: b"Ready" in request(f"{PROM}/-/ready"), 120)
    wait_for(
        "Gateway scraped",
        lambda: any(
            t["labels"].get("job") == "gateway" and t["health"] == "up"
            for t in get_json(f"{PROM}/api/v1/targets")["data"]["activeTargets"]
        ),
        120,
    )
    wait_for("Grafana healthy", lambda: get_json(f"{GRAFANA}/api/health").get("database") == "ok", 180)
    note("Stack", "gateway ready, Prometheus scraping it, Grafana healthy")

    # 2. Healthy baseline, then the dashboard
    fault({"reset": True})
    ratio = success_ratio(start_load(45))
    if ratio < 0.99:
        fail("Healthy baseline", f"success ratio {ratio}")
    note("Healthy baseline", f"success ratio {ratio:.3f} over 45 s at 15 req/s")
    time.sleep(10)
    dash = get_json(f"{GRAFANA}/api/dashboards/uid/{DASHBOARD_UID}", auth=GRAFANA_AUTH)["dashboard"]
    note("Dashboard", f"provisioned: {dash['title']!r}, {len(dash['panels'])} panels")
    check_panels(dash, {"Circuit: primary", "Requests per second by outcome", "Provider attempts by result"})
    if alert_state(ALERT) != "inactive":
        fail("Healthy baseline", f"{ALERT} is {alert_state(ALERT)} before any fault")

    # 3. Primary provider outage
    fault({"provider": "primary", "error_rate": 1.0})
    injected = time.monotonic()
    note("Fault injected", "primary provider fails 100% of calls")
    outage_load = start_load(150)
    wait_for(f"{ALERT} firing", lambda: alert_state(ALERT) == "firing", 170, every=5)
    note(f"{ALERT} firing", f"{time.monotonic() - injected:.0f}s after the fault")
    # The breaker probes half-open every 15 s and re-opens at once, so allow a moment for an "open" sample.
    wait_for("Circuit open", lambda: prom_value('gateway_circuit_state{provider="primary"}') == 2, 40, every=2)
    circuit_panel = next(p for p in dash["panels"] if p["title"] == "Circuit: primary")
    wait_for(
        "Dashboard 'Circuit: primary' shows open",
        lambda: 2.0 in series_values(grafana_query(circuit_panel["targets"][0]), "A"),
        40,
        every=2,
    )
    note("Circuit open", "gateway_circuit_state is 2 in Prometheus and on the dashboard panel")
    ratio = success_ratio(outage_load)
    if ratio < 0.99:
        fail("Outage", f"only {ratio:.3f} of requests were answered during the outage")
    note("Outage", f"{ratio:.3f} of requests still answered through the fallback")

    # 4. Recovery
    fault({"reset": True})
    note("Fault cleared", "primary provider healthy again")
    recovery_load = start_load(40)
    wait_for("Circuit closes", lambda: prom_value('gateway_circuit_state{provider="primary"}') == 0, 90, every=5)
    note("Circuit closed", "gateway_circuit_state is back to 0")
    wait_for(f"{ALERT} resolves", lambda: alert_state(ALERT) == "inactive", 90, every=5)
    note(f"{ALERT} resolved", "alert is inactive again")
    success_ratio(recovery_load)

    finish()


if __name__ == "__main__":
    main()

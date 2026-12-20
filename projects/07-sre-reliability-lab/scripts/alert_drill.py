#!/usr/bin/env python3
"""Hold a chaos fault long enough for the real alerts to fire, and time them.

The 20-second experiments only *project* what the alerts would do. This runs the same experiment for 15 minutes
against the running compose stack (`make up`) and records what Prometheus and Alertmanager actually did:

  1. quiet before the fault
  2. the scenario's fast-burn page fires and reaches Alertmanager on the `pager` route
  3. the slow-burn ticket for the same SLO fires too, and Alertmanager suppresses it while the page is active
  4. no alert fires for any other SLO
  5. the page resolves after the fault is cleared

    python scripts/alert_drill.py chaos/scenarios/checkout-errors.yaml --report game-days/alerts-checkout-errors.md

Exit code 0 only if all five hold and the experiment's own hypothesis held.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROM, ALERTMANAGER = "http://127.0.0.1:9090", "http://127.0.0.1:9093"
LIMIT_AFTER_FAULT_SECONDS = 900  # for the page to resolve and the ticket to be seen


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=10) as resp:  # noqa: S310
        return json.loads(resp.read())


def firing_in_prometheus() -> dict[str, dict]:
    alerts = get_json(f"{PROM}/api/v1/alerts")["data"]["alerts"]
    return {a["labels"]["alertname"]: a["labels"] for a in alerts if a["state"] == "firing"}


def active_in_alertmanager() -> dict[str, dict]:
    return {a["labels"]["alertname"]: a for a in get_json(f"{ALERTMANAGER}/api/v2/alerts?active=true&inhibited=true")}


def wait_for_scrape() -> None:
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        try:
            targets = get_json(f"{PROM}/api/v1/targets")["data"]["activeTargets"]
            if any(t["labels"]["job"] == "shop-api" and t["health"] == "up" for t in targets):
                get_json(f"{ALERTMANAGER}/api/v2/status")
                return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(2)
    sys.exit("Prometheus never scraped shop-api")


class Experiment:
    """The chaos runner in a subprocess, with the moments the fault was injected and cleared."""

    def __init__(self, scenario: Path, seconds: int, out: Path) -> None:
        self.injected: float | None = None
        self.cleared: float | None = None
        self.out = out
        command = [sys.executable, "-u", str(ROOT / "chaos/runner.py"), str(scenario), "--duration", str(seconds), "--json", str(out)]
        self.process = subprocess.Popen(command, stdout=subprocess.PIPE, text=True)  # noqa: S603
        threading.Thread(target=self._follow, daemon=True).start()

    def _follow(self) -> None:
        for line in self.process.stdout:
            print(f"  runner | {line}", end="", flush=True)
            if line.startswith("injected"):
                self.injected = time.monotonic()
            elif line.startswith("during fault"):
                self.cleared = time.monotonic()


def observe(experiment: Experiment, page: str, ticket: str) -> dict:
    seen: dict = {"fired": {}, "labels": {}, "receiver": None, "delivered": None, "suppressed": None, "resolved": None}
    while True:
        now = time.monotonic()
        if experiment.injected is None:
            if experiment.process.poll() is not None:
                return seen
            time.sleep(0.5)
            continue
        since = now - experiment.injected
        try:
            firing, active = firing_in_prometheus(), active_in_alertmanager()
        except (urllib.error.URLError, ConnectionError, TimeoutError) as err:
            print(f"  poll failed: {err}", flush=True)
            time.sleep(2)
            continue
        for name, labels in firing.items():
            if name not in seen["fired"]:
                seen["fired"][name], seen["labels"][name] = since, labels
                print(f"[{since:5.0f}s] {name} firing in Prometheus ({labels['severity']})", flush=True)
        if page in active and seen["delivered"] is None:
            seen["delivered"], seen["receiver"] = since, active[page]["receivers"][0]["name"]
            print(f"[{since:5.0f}s] {page} in Alertmanager, receiver {seen['receiver']}", flush=True)
        if ticket in active and active[ticket]["status"]["inhibitedBy"] and seen["suppressed"] is None:
            seen["suppressed"] = since
            print(f"[{since:5.0f}s] {ticket} suppressed by the page", flush=True)
        if experiment.cleared is not None:
            after = now - experiment.cleared
            if page in seen["fired"] and page not in firing and seen["resolved"] is None:
                seen["resolved"] = after
                print(f"[{since:5.0f}s] {page} resolved, {after:.0f}s after the fault was cleared", flush=True)
            if (seen["resolved"] is not None and seen["suppressed"] is not None) or after > LIMIT_AFTER_FAULT_SECONDS:
                return seen
        time.sleep(2)


def report(scenario: dict, seconds: int, baseline: int, seen: dict, result: dict, page: str, ticket: str, checks: dict[str, bool]) -> str:
    projected = result["projection"]["if_sustained"]["FastBurn"]["after_minutes"]
    thin = "its six-hour and longer" if baseline >= 3600 else "its one-hour and longer"

    def at(value: float | None) -> str:
        return "never" if value is None else f"{value:.0f} s"

    lines = [
        f"# Alert drill: {scenario['name']}, held for {seconds // 60} minutes",
        "",
        f"**Verdict:** `{'PASSED' if all(checks.values()) else 'FAILED'}` · {time.strftime('%Y-%m-%d', time.gmtime())}",
        "",
        "| What happened | When |",
        "|---|---|",
        f"| `{page}` firing in Prometheus | {at(seen['fired'].get(page))} after the fault |",
        f"| The same page in Alertmanager, receiver `{seen['receiver']}` | {at(seen['delivered'])} after the fault |",
        f"| `{ticket}` firing, and suppressed by the page | {at(seen['suppressed'])} after the fault |",
        f"| `{page}` resolved | {at(seen['resolved'])} after the fault was cleared |",
        "",
        f"Bad-event ratio during the fault, from the service's own metrics: **{result['server_side_sli_bad_ratio']:.1%}** over "
        f"{result['phases']['injection']['n']:,} requests.",
        "",
        "## Every alert that fired",
        "| Alert | Severity | After |",
        "|---|---|---|",
        *(f"| `{n}` | {seen['labels'][n]['severity']} | {t:.0f} s |" for n, t in sorted(seen["fired"].items(), key=lambda kv: kv[1])),
        "",
        "## Checks",
        *(f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in checks.items()),
        "",
        "## What this does not prove",
        f"Prometheus had about {baseline // 60} minutes of history before the fault, so {thin} windows held only those minutes "
        f"and filled with errors faster than they would in production. The simulator, which assumes full windows, puts the page "
        f"at {projected} minutes. The receivers are placeholders: Alertmanager routed the page, and no person was paged.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("scenario", type=Path)
    parser.add_argument("--duration", type=int, default=900, help="seconds to hold the fault (default 900)")
    parser.add_argument("--baseline", type=int, default=120, help="seconds of healthy traffic first (default 120)")
    parser.add_argument("--report", type=Path, help="write a Markdown report here")
    args = parser.parse_args()
    scenario = yaml.safe_load(args.scenario.read_text())
    page = scenario["expect"]["alerts"][0]
    ticket = page.replace("FastBurn", "SlowBurn")

    wait_for_scrape()
    print(f"healthy traffic for {args.baseline}s", flush=True)
    time.sleep(args.baseline)
    quiet = not firing_in_prometheus()

    with tempfile.TemporaryDirectory() as tmp:
        experiment = Experiment(args.scenario, args.duration, Path(tmp) / "result.json")
        try:
            seen = observe(experiment, page, ticket)
            held = experiment.process.wait(timeout=60) == 0
        finally:
            if experiment.process.poll() is None:
                experiment.process.terminate()  # the runner clears the fault on its way out
        if not experiment.out.exists():
            sys.exit("the experiment produced no result")
        result = json.loads(experiment.out.read_text())

    slo = seen["labels"].get(page, {}).get("slo")
    checks = {
        "no alert before the fault": quiet,
        "the experiment's own hypothesis held": held,
        f"{page} reached Alertmanager on the pager route": seen["receiver"] == "pager",
        f"{ticket} was suppressed while the page was active": seen["suppressed"] is not None,
        "no alert fired for another SLO": all(labels["slo"] == slo for labels in seen["labels"].values()),
        "the page resolved after the fault": seen["resolved"] is not None,
    }
    if "projection" not in result:
        sys.exit(f"the experiment stopped early: {result.get('verdict')}")
    text = report(scenario, args.duration, args.baseline, seen, result, page, ticket, checks)
    if args.report:
        args.report.write_text(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as out:
            out.write(text)
    print(text)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""SLO report on FutIn's real traffic, from the CloudWatch counts in reports/data/.

    python scripts/real_traffic_report.py            # write the report
    python scripts/real_traffic_report.py --check    # fail if the committed report is stale

It refuses to write anything when the five-minute buckets, the daily rows and the published totals do not agree.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from slogen.policies import POLICIES, BurnPolicy  # noqa: E402
from slogen.simulate import Incident, budget_report, minutes, simulate  # noqa: E402

DATA = ROOT / "reports" / "data" / "futin-requests-2026-12-07_13.json"
REPORT = ROOT / "reports" / "futin-slo-2026-12-07_13.md"

# FutIn's deployed burn alarms, read from CloudWatch on 2026-12-20: 7.2% over 1 h and 5 min, 3% over 6 h and 30 min,
# each after one evaluation period. Against a 0.5% error budget those are the 14.4x and 6x policies.
FUTIN_ALARMS = (
    BurnPolicy("Fast burn", "1h", "5m", 14.4, "page", 1, "7.2% errors"),
    BurnPolicy("Slow burn", "6h", "30m", 6.0, "page", 1, "3% errors"),
)
SLO_WINDOW = "30d"
BUCKET_MINUTES = 5


class DataError(ValueError):
    pass


def check_totals(data: dict) -> None:
    """The daily rows must reproduce every total the FutIn page publishes."""
    days, published = data["days"], data["published_totals"]
    summed = {key: sum(d[key] or 0 for d in days) for key in ("dev", "production", "slow")}
    summed["requests"] = summed["dev"] + summed["production"]
    wrong = [f"{key}: days add up to {value}, page says {published[key]}" for key, value in summed.items() if value != published[key]]
    if published["server_errors"] != 0:
        wrong.append(f"server_errors: the report text is written for 0, data says {published['server_errors']}")
    for day in days:
        rows = {env: [b for b in data["buckets"][env] if b[0].startswith(day["day"])] for env in ("dev", "production")}
        found = {env: sum(b[1] for b in rows[env]) for env in rows}
        found["slow"] = sum(b[2] for env in rows for b in rows[env])
        wrong += [f"{day['day']} {key}: buckets add up to {n}, the day says {day[key]}" for key, n in found.items() if n != (day[key] or 0)]
    if any(b[3] for env in data["buckets"] for b in data["buckets"][env]):
        wrong.append("server_errors: a bucket holds one, the total says 0")
    if wrong:
        raise DataError("; ".join(wrong))


def requests_on(day: dict) -> int:
    return day["dev"] + (day["production"] or 0)


def zero_failure_bound(total: int) -> float:
    """Rule of three: with 0 failures in n independent trials, the 95% upper bound on the failure rate is about 3/n."""
    return 3 / total


def failures_to_cross(requests: float, threshold: float) -> int:
    """Fewest failed requests that put a window of this size above the threshold (it must be exceeded, not met)."""
    return math.floor(threshold * max(1, round(requests)) + 1e-9) + 1


class Traffic:
    """One environment's week in five-minute steps, for asking what a sliding window would have seen."""

    def __init__(self, data: dict, env: str):
        start = datetime.fromisoformat(data["period"]["first_day"] + "T00:00+00:00")
        end = datetime.fromisoformat(data["period"]["last_day"] + "T00:00+00:00") + timedelta(days=1)
        if env == "production":
            start = datetime.fromisoformat(data["production_live_from"])
        self.start, step = start, timedelta(minutes=BUCKET_MINUTES)
        self.requests, self.slow = [0] * ((end - start) // step), [0] * ((end - start) // step)
        for at, requests, slow, _ in data["buckets"][env]:
            index = (datetime.fromisoformat(at) - start) // step
            self.requests[index], self.slow[index] = requests, slow

    def window(self, last: int, length: str) -> tuple[int, int]:
        """Requests and slow requests in the window that ends with this bucket."""
        span = slice(max(0, last + 1 - minutes(length) // BUCKET_MINUTES), last + 1)
        return sum(self.requests[span]), sum(self.slow[span])

    def judged(self, minimums: dict, *windows: str) -> float:
        """Share of the time when every one of these windows held enough requests to be judged."""
        steps = range(len(self.requests))
        return sum(all(self.window(i, w)[0] >= minimums[w] for w in windows) for i in steps) / len(steps)

    def worst_slow(self, minimums: dict, window: str) -> tuple[float, int, int, str]:
        """Highest slow ratio among the windows with enough requests: ratio, slow, requests, end time."""
        best = (0.0, 0, 0, "")
        for i in range(len(self.requests)):
            requests, slow = self.window(i, window)
            if requests >= minimums[window] and slow / requests > best[0]:
                end = self.start + timedelta(minutes=BUCKET_MINUTES * (i + 1))
                best = (slow / requests, slow, requests, f"{end:%Y-%m-%d %H:%M}")
        return best


def pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def table(header: list[str], rows: list[list[str]]) -> list[str]:
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header), *("| " + " | ".join(r) + " |" for r in rows), ""]


def latency_section(data: dict) -> list[str]:
    objective, total = data["slo"]["latency_percent"], data["published_totals"]["requests"]
    slow = data["published_totals"]["slow"]
    rows = []
    for day in data["days"]:
        n = requests_on(day)
        r = budget_report(objective, "1d", n - day["slow"], n)
        rows.append([day["day"], f"{n:,}", str(day["slow"]), pct(r["sli"]), f"{r['budget_consumed']:.2f}x"])
    week = budget_report(objective, "7d", total - slow, total)
    rows.append(["**Week**", f"**{total:,}**", f"**{slow}**", f"**{pct(week['sli'])}**", f"**{week['budget_consumed']:.2f}x**"])
    worst = max(data["days"], key=lambda d: d["slow"] / requests_on(d))
    worst_burn = worst["slow"] / requests_on(worst) / (1 - objective / 100)
    return [
        f"## Latency: {objective}% under {data['slo']['latency_threshold_ms']} ms",
        "",
        "Burn rate 1x means spending the error budget exactly as fast as the objective allows.",
        "",
        *table(["Day (UTC)", "Requests", "Slow", "Under 250 ms", "Burn rate"], rows),
        f"The week met the objective and used **{pct(week['budget_consumed'], 0)} of its allowance**: {slow} slow requests where "
        f"{week['allowed_bad_events']:.0f} were allowed. The worst day was {worst['day']}, at {worst_burn:.2f}x, so no whole day burned "
        "faster than the budget allows.",
        "",
    ]


def availability_section(data: dict) -> list[str]:
    objective, totals = data["slo"]["availability_percent"], data["published_totals"]
    rows = []
    for label, n in (("Dev and production", totals["requests"]), ("Production only", totals["production"])):
        bound = zero_failure_bound(n)
        rows.append([label, f"{n:,}", "0", pct(bound, 3), pct(1 - bound, 2)])
    return [
        f"## Availability: {objective}% without a server error",
        "",
        "Zero errors does not mean 100%. With no failures in *n* requests, the rule of three puts the 95% upper bound on the failure",
        "rate at about 3/*n*:",
        "",
        *table(["Traffic", "Requests", "Server errors", "Failure rate at most", "Availability at least"], rows),
        f"Both are above the {objective}% objective. Two limits on that:",
        "",
        "- The bound treats requests as independent. Real failures come in bursts, so this describes one week and predicts nothing.",
        "- The API counts its own requests, so a request that never reached it is missing here. The one deploy probed from outside",
        "  (dev, 2026-12-14) returned about 7 s of 502 from the proxy. This metric cannot see errors like those, and an uptime probe",
        "  every 5 minutes usually misses them too.",
        "",
    ]


def latency_burst_section(data: dict) -> list[str]:
    minimums, rows = data["alarm_minimum_requests"], []
    for env in ("dev", "production"):
        traffic = Traffic(data, env)
        for window in ("5m", "30m", "1h", "6h"):
            ratio, slow, requests, end = traffic.worst_slow(minimums, window)
            rows.append([env, window, f"{slow} of {requests}", pct(ratio), end])
    return [
        "### Inside the days",
        "",
        "Daily figures hide bursts, so this looks at every window in five-minute steps and keeps the slowest one that held enough",
        "requests to judge (the same minimums FutIn's alarms use):",
        "",
        *table(["Environment", "Window", "Slow requests", "Share slow", "Window ended (UTC)"], rows),
        "There were bursts. Production's worst came a little over an hour after the closed test moved there, and they were small: a",
        "handful of requests each. None of these would have paged under this project's two paging policies, which need 72% slow over",
        "1 h and 5 min, or 30% over 6 h and 30 min. The likely cause is sign-in, which hashes passwords and",
        "takes about 1 s on purpose: everyone had to sign in again after the move. I have not confirmed it from the logs.",
        "",
    ]


def alarm_volume_section(data: dict) -> list[str]:
    minimums, budget = data["alarm_minimum_requests"], 1 - data["slo"]["availability_percent"] / 100
    traffic = {env: Traffic(data, env) for env in ("dev", "production")}
    rows = []
    for policy in FUTIN_ALARMS:
        threshold = policy.burn_rate * budget
        windows = (policy.long_window, policy.short_window)
        for window in windows:
            least = minimums[window]
            shares = [pct(traffic[env].judged(minimums, window)) for env in traffic]
            rows.append([policy.name, window, pct(threshold), str(least), str(failures_to_cross(least, threshold)), *shares])
        shares = [f"**{pct(traffic[env].judged(minimums, *windows))}**" for env in traffic]
        rows.append([f"**{policy.name}**", "**both**", "", "", "", *shares])
    fast = traffic["production"].judged(minimums, "1h", "5m")
    slow = traffic["production"].judged(minimums, "6h", "30m")
    header = ["Alarm", "Window", "Threshold", "Minimum requests", "Errors to cross it then", "Dev could judge", "Production could judge"]
    return [
        "## Could the burn alarms have fired?",
        "",
        "Mostly not. FutIn's alarms compare the server-error ratio with a threshold, and count a window with too few requests as healthy.",
        "The last two columns are the share of the week when a window held enough requests to be judged at all:",
        "",
        *table(header, rows),
        f"An alarm needs both of its windows, so in production the fast one could judge {pct(fast, 0)} of the time and the slow one",
        f"{pct(slow, 0)}. The rest of the time `OK` meant 'not enough requests', not 'healthy'. The minimums are still right:",
        "without them, one error in a quiet hour would page someone. The `app-down` probe does not depend on",
        "traffic, so it covers the quiet hours.",
        "",
        "No burn-rate alarm left `OK` that week (alarm history, read 2026-12-20). That covers **errors only**: the alarm definitions",
        "read the same day show that all six per environment watch the error ratio, and none watches latency.",
        "",
    ]


def simulated_rows(objective: float, policies, ratios: tuple[float, ...], duration: int) -> list[list[str]]:
    rows = []
    for ratio in ratios:
        for r in simulate(objective, SLO_WINDOW, Incident(0, duration, ratio), policies):
            # detection_delay is a zero-based minute index, so the alert fires at the end of that minute
            after = f"{r.detection_delay + 1} min" if r.fired else "does not fire"
            rows.append([pct(ratio, 0), r.policy.name, f"{r.policy.long_window} and {r.policy.short_window}", pct(r.threshold), after])
    return rows


def simulation_section(data: dict) -> list[str]:
    header = ["Bad requests", "Alarm", "Windows", "Threshold", "Fires after"]
    return [
        "## Simulated, not observed",
        "",
        "None of this happened. It is `slogen simulate` replaying a constant incident of 8 hours, with constant traffic, no history before",
        f"it and enough requests in every window. The SLO window is {SLO_WINDOW}, as in FutIn's written objectives.",
        "",
        "**Server errors, through FutIn's published thresholds** (each alarm fires after one evaluation period, taken here as a minute):",
        "",
        *table(header, simulated_rows(data["slo"]["availability_percent"], FUTIN_ALARMS, (1.0, 0.1, 0.05), 480)),
        "These alarms need the API to answer with errors. A stopped API reports no requests at all, and an empty window counts as",
        "healthy, so a full stop should be caught by the `app-down` probe and not by these.",
        "",
        "**Slow requests, through this project's two paging policies.** FutIn has no latency alarm; this is what one",
        "would do with the 95% objective:",
        "",
        *table(header, simulated_rows(data["slo"]["latency_percent"], POLICIES[:2], (1.0, 0.5, 0.2), 480)),
        "A 95% objective can burn at 20x at most, so the 14.4x policy needs 72% of requests to be slow. With every request slow it still",
        "takes 45 minutes, which is worth knowing before copying policies meant for a 99.9% objective onto this one.",
        "",
    ]


def closing_section() -> list[str]:
    return [
        "## What this does not prove",
        "",
        "- **That the alarms work.** None has fired on real traffic.",
        "- **The exact minutes an alarm could judge.** The windows here move in five-minute steps; CloudWatch can evaluate more often.",
        "- **Anything about scale.** 4,584 requests from a closed test, part of them dev's demo traffic, is a small sample.",
        "",
        "## What I would do next",
        "",
        "1. Decide whether the latency objective gets an alarm. Today it is measured and nothing pages on it.",
        "2. Send a steady trickle of synthetic requests, so the alarms can judge quiet hours too.",
        "3. Confirm from the logs that sign-in was the slow part on 2026-12-11. If it is, give it its own objective.",
        "",
    ]


def render(data: dict) -> str:
    check_totals(data)
    source = data["provenance"]
    lines = [
        "# SLO report: FutIn, 2026-12-07 to 2026-12-13",
        "",
        "<!-- Generated by scripts/real_traffic_report.py. Edit the data or the script, not this file. -->",
        "",
        "Real traffic from [FutIn](../../../showcase/4-fut-in.md), the product I run on AWS, put through this lab's error-budget maths.",
        "",
        f"**Source:** CloudWatch, one-minute data read on {source['read_from_aws_on']} and kept as five-minute counts in",
        f"[`{DATA.name}`](data/{DATA.name}). They add up exactly to the daily counts the FutIn page",
        "published from an earlier read on 2026-12-14. The script fails if they ever stop agreeing.",
        "",
    ]
    for section in (latency_section, latency_burst_section, availability_section, alarm_volume_section, simulation_section):
        lines += section(data)
    lines += closing_section()
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SLO report on FutIn's real traffic")
    parser.add_argument("--data", type=Path, default=DATA)
    parser.add_argument("-o", "--output", type=Path, default=REPORT)
    parser.add_argument("--check", action="store_true", help="fail if the output file is stale")
    args = parser.parse_args(argv)
    try:
        text = render(json.loads(args.data.read_text(encoding="utf-8")))
    except DataError as err:
        print(f"ERROR {args.data.name}: {err}", file=sys.stderr)
        return 1
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.exists() else None
        if current != text:
            print(f"STALE: {args.output} does not match the data; run `make traffic-report`", file=sys.stderr)
            return 1
        print(f"OK: {args.output.name} is up to date")
        return 0
    args.output.write_text(text, encoding="utf-8")
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

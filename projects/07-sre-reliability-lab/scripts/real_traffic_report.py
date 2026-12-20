#!/usr/bin/env python3
"""SLO report on FutIn's real traffic, from the daily counts in reports/data/.

    python scripts/real_traffic_report.py            # write the report
    python scripts/real_traffic_report.py --check    # fail if the committed report is stale

It refuses to write anything when the daily rows do not add up to the published totals.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from slogen.policies import POLICIES, BurnPolicy  # noqa: E402
from slogen.simulate import Incident, budget_report, minutes, simulate  # noqa: E402

DATA = ROOT / "reports" / "data" / "futin-requests-2026-12-07_13.json"
REPORT = ROOT / "reports" / "futin-slo-2026-12-07_13.md"

# FutIn's deployed burn alarms, as showcase/4-fut-in.md describes them: 7.2% over 1 h and 5 min, 3% over 6 h and
# 30 min. Against a 0.5% error budget those are the 14.4x and 6x policies. The page does not say how many periods
# an alarm waits, so one minute is assumed here.
FUTIN_ALARMS = (
    BurnPolicy("Fast burn", "1h", "5m", 14.4, "page", 1, "7.2% errors"),
    BurnPolicy("Slow burn", "6h", "30m", 6.0, "page", 1, "3% errors"),
)
ASSUMED_SLO_WINDOW = "30d"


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


def alarm_volume_section(data: dict) -> list[str]:
    per_day = data["published_totals"]["requests"] / len(data["days"])
    busiest = max(data["days"], key=lambda d: d["production"] or 0)
    budget = 1 - data["slo"]["availability_percent"] / 100
    rows = []
    for policy in FUTIN_ALARMS:
        threshold = policy.burn_rate * budget
        for window in (policy.long_window, policy.short_window):
            share = minutes(window) / 1440
            peak = busiest["production"] * share
            crossing = str(failures_to_cross(peak, threshold))
            rows.append([policy.name, window, pct(threshold), f"{per_day * share:.1f}", f"{peak:.1f}", crossing])
    short = busiest["production"] * 5 / 1440
    header = ["Alarm", "Window", "Threshold", "Requests, average day", "Requests, busiest production day", "Errors that cross it"]
    return [
        "## Is there enough traffic for the burn alarms?",
        "",
        "FutIn's deployed alarms compare the server-error ratio with 7.2% (over 1 h and 5 min) and 3% (over 6 h and 30 min). Each",
        f"environment has its own set. Requests per window, if traffic were spread evenly over the day ({per_day:.0f} a day is the week's",
        f"average for both environments; production's busiest day was {busiest['day']} with {busiest['production']:,}):",
        "",
        *table(header, rows),
        f"Even on production's busiest day a 5-minute window holds about {short:.0f} requests, so **one** failed request crosses the short",
        "threshold. The short windows carry almost no information at this volume and the long windows do the deciding.",
        "",
        "FutIn also counts a window with too few requests as healthy. That stops one error from paging, and it means an `OK` at this",
        "traffic can be 'not enough requests to judge'. The minimum is not on the page, so this report cannot say how many of the week's",
        "windows were judged.",
        "",
        "The FutIn page says no burn-rate alarm changed state that week (alarm history, read 2026-12-14). That covers **errors only**:",
        "as the page describes them, all six alarms per environment watch the error ratio, and none watches latency.",
        "",
    ]


def simulated_rows(objective: float, policies, ratios: tuple[float, ...], duration: int) -> list[list[str]]:
    rows = []
    for ratio in ratios:
        for r in simulate(objective, ASSUMED_SLO_WINDOW, Incident(0, duration, ratio), policies):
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
        f"it and enough requests in every window. The {ASSUMED_SLO_WINDOW} SLO window is an assumption.",
        "",
        "**Server errors, through FutIn's published thresholds** (assuming an alarm fires on its first minute over the line):",
        "",
        *table(header, simulated_rows(data["slo"]["availability_percent"], FUTIN_ALARMS, (1.0, 0.1, 0.05), 480)),
        "These alarms need the API to answer with errors. A stopped API reports no requests at all, and an empty window counts as",
        "healthy, so a full stop should be caught by the `app-down` probe and not by these.",
        "",
        "**Slow requests, through this project's two paging policies.** The FutIn page describes no latency alarm; this is what one",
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
        "- **That no burst crossed a threshold.** Daily counts hide anything shorter than a day. Only per-minute data could show it.",
        "- **That the alarms work.** None has fired on real traffic.",
        "- **Anything about scale.** 4,584 requests from a closed test, part of them dev's demo traffic, is a small sample.",
        "",
        "## What I would do next",
        "",
        "1. Read per-minute request, error and slow counts from CloudWatch and replace the hand-copied file.",
        "2. Decide whether the latency objective gets an alarm. As published, it is measured and nothing pages on it.",
        "3. Publish the minimum request count next to the alarm thresholds, so an `OK` can be read correctly.",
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
        f"**Source:** CloudWatch, read on {source['read_from_aws_on']}. The daily counts were copied by hand from the FutIn page into",
        f"[`{DATA.name}`](data/{DATA.name}) on {source['transcribed_on']}; this project has not read CloudWatch itself. The script",
        "fails if the days do not add up to the page's totals.",
        "",
    ]
    lines += latency_section(data) + availability_section(data) + alarm_volume_section(data) + simulation_section(data) + closing_section()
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

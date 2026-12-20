#!/usr/bin/env python3
"""Regenerate the measured tables from the newest snapshot, and check the pages still agree with it.

    python3 scripts/scorecard/render.py                        # rewrite the tables
    python3 scripts/scorecard/render.py --check --max-age 30   # fail if a page disagrees or the snapshot is old

Tables sit between `<!-- scorecard:NAME -->` and `<!-- /scorecard:NAME -->`. Sentences are written by hand, so the
check also looks for figures repeated in prose and fails when one matches no snapshot. Older snapshots count, because a
sentence about an earlier week stays true.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SNAPSHOTS = Path(__file__).resolve().parent / "snapshots"
FUTIN, README, CAPACITY = "showcase/4-fut-in.md", "README.md", "showcase/capacity-and-cost.md"
BLOCKS = {FUTIN: ("summary", "usage"), README: ("summary",)}
LATENCY_TARGET = 95


class ScorecardError(ValueError):
    pass


def snapshot_files(folder: Path) -> list[Path]:
    files = sorted(folder.glob("????-??-??.json"))
    if not files:
        raise ScorecardError(f"no snapshot in {folder}")
    return files


def totals(snap: dict) -> dict:
    days = snap["requests"]["days"]
    out = {key: sum(d[key] or 0 for d in days) for key in ("dev", "production", "slow")}
    out["all"] = out["dev"] + out["production"]
    if not out["all"]:
        raise ScorecardError("the snapshot has no requests")
    if out["slow"] > out["all"]:
        raise ScorecardError("more slow requests than requests")
    out["fast_percent"] = f"{100 * (1 - out['slow'] / out['all']):.1f}"
    return out


def cpu(value: dict | None) -> str:
    return f"{value['average']:.1f}% average, {value['peak']:.1f}% peak" if value else "not read"


def backups(value: dict | None) -> str:
    return f"{value['verified']} of {value['nights']} verified ({value['first']} to {value['last']})" if value else "not read"


def summary_table(snap: dict) -> str:
    t, alarms = totals(snap), snap["alarms"]
    hosts, nights = snap["cpu_percent"], snap["backups_verified"]
    rows = [
        ("Requests", f"{t['all']:,} (dev {t['dev']:,}, production {t['production']:,})"),
        ("Server errors (5xx)", f"{snap['requests']['server_errors']:,}"),
        ("Under 250 ms", f"{t['fast_percent']}% (the target is {LATENCY_TARGET}%)"),
        ("Host CPU, dev", cpu(hosts["dev"])),
        ("Host CPU, production", cpu(hosts["production"])),
        ("Alarms in `OK`", f"{alarms['ok']} of {alarms['total']} on {snap['read_on']}"),
        ("Nightly backups in S3, dev", backups(nights["dev"])),
        ("Nightly backups in S3, production", backups(nights["production"])),
        ("AWS usage for the period", f"${snap['cost_usd']['period_total']:.2f} (the last day can still grow)"),
    ]
    period = snap["period"]
    head = [f"| AWS, {period['first_day']} to {period['last_day']} (read {snap['read_on']}) | |", "|---|---|"]
    return "\n".join(head + [f"| {name} | {value} |" for name, value in rows])


def usage_table(snap: dict) -> str:
    def count(value: int | None) -> str:
        return "no data" if value is None else f"{value:,}"

    head = ["| Day (UTC) | Dev requests | Production requests | Slower than 250 ms |", "|---|---|---|---|"]
    return "\n".join(head + [f"| {d['day']} | {count(d['dev'])} | {count(d['production'])} | {d['slow']} |" for d in snap["requests"]["days"]])


TABLES = {"summary": summary_table, "usage": usage_table}


def render_page(text: str, names: tuple[str, ...], snap: dict, page: str) -> str:
    for name in names:
        start, end = f"<!-- scorecard:{name} -->", f"<!-- /scorecard:{name} -->"
        if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
            raise ScorecardError(f"{page}: expected one '{start}' followed by one '{end}'")
        before, rest = text.split(start)
        text = f"{before}{start}\n{TABLES[name](snap)}\n{end}{rest.split(end)[1]}"
    return text


def expected_figures(snap: dict) -> dict[str, str]:
    t = totals(snap)
    return {
        r"([\d,]+) requests(?: \([^)]*\))?, 0 server errors": f"{t['all']:,}",
        r"served ([\d,]+) requests in the week": f"{t['all']:,}",
        r"([\d,]+) requests (?:in a week )?across both environments": f"{t['all']:,}",
        r"(\d+\.\d+)% under 250 ms": t["fast_percent"],  # the decimal tells a measurement from the 95% target
        r"dev ([\d,]+), production [\d,]+\)": f"{t['dev']:,}",
        r"dev [\d,]+, production ([\d,]+)\)": f"{t['production']:,}",
        r"7 days cost \$([\d.]+)": f"{snap['cost_usd']['period_total']:.2f}",
    }


def prose_problems(text: str, snaps: list[dict], page: str) -> list[str]:
    """Figures repeated in hand-written sentences. A person has to fix these, because the sentence may need to change too."""
    figures = [expected_figures(snap) for snap in snaps]
    problems = []
    for pattern in figures[0]:
        known = [f[pattern] for f in figures]
        for match in re.finditer(pattern, text):
            if match.group(1) not in known:
                line = text.count("\n", 0, match.start()) + 1
                problems.append(f"{page}:{line}: says '{match.group(0)}', the snapshots say {' or '.join(known)}")
    return problems


def age_in_days(snap: dict, today: date) -> int:
    return (today - date.fromisoformat(snap["read_on"])).days


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--snapshots", type=Path, default=SNAPSHOTS)
    parser.add_argument("--check", action="store_true", help="change nothing; fail if a page disagrees with the snapshot")
    parser.add_argument("--max-age", type=int, metavar="DAYS", help="with --check, also fail if the snapshot is older than this")
    parser.add_argument("--today", type=date.fromisoformat, default=datetime.now(UTC).date(), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    problems = []
    try:
        files = snapshot_files(args.snapshots)
        snaps = [json.loads(f.read_text(encoding="utf-8")) for f in files]
        path, snap = files[-1], snaps[-1]
        rendered = {}
        for page in (FUTIN, README, CAPACITY):
            text = (args.root / page).read_text(encoding="utf-8")
            rendered[page] = render_page(text, BLOCKS.get(page, ()), snap, page)
            if rendered[page] != text:
                problems.append(f"{page}: a generated table is stale; run python3 scripts/scorecard/render.py")
    except ScorecardError as err:
        print(f"ERROR {err}", file=sys.stderr)
        return 1

    if not args.check:
        for page, text in rendered.items():
            (args.root / page).write_text(text, encoding="utf-8")
        print(f"Tables rendered from {path.name}")
        problems = []
    for page, text in rendered.items():
        problems += prose_problems(text, snaps, page)
    age = age_in_days(snap, args.today)
    if args.check and args.max_age is not None and age > args.max_age:
        problems.append(f"{path.name} is {age} days old (limit {args.max_age}): collect a new one")
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"OK: pages agree with {path.name} ({snap['source']}, {age} days old)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

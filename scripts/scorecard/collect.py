#!/usr/bin/env python3
"""Read FutIn's numbers from AWS and write a dated snapshot for render.py.

First run against AWS on 2026-12-20. The tests use made-up responses in the same shape.

    cp scripts/scorecard/config.example.json scripts/scorecard/config.json   # fill it in; git ignores it
    python3 scripts/scorecard/collect.py --profile <read-only profile>

It calls the AWS CLI with the read operations in READ_ONLY and refuses anything else. Each run makes one Cost Explorer
request, which AWS bills; the cost of the last day can still grow after it is read. The snapshot holds counts and dates only: no account id, instance id or bucket name.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
READ_ONLY = {
    ("cloudwatch", "get-metric-data"),
    ("cloudwatch", "describe-alarms"),
    ("ce", "get-cost-and-usage"),
    ("s3api", "list-objects-v2"),
    ("s3", "cp"),  # only ever to stdout, see Aws.read_object
}


class CollectError(RuntimeError):
    pass


class Aws:
    def __init__(self, region: str, profile: str | None, run=subprocess.run):
        self.region, self.profile, self.run = region, profile, run

    def _call(self, service: str, operation: str, *args: str) -> str:
        if (service, operation) not in READ_ONLY:
            raise CollectError(f"refusing {service} {operation}: not on the read-only list")
        command = ["aws", service, operation, *args, "--region", self.region]
        if self.profile:
            command += ["--profile", self.profile]
        done = self.run(command, capture_output=True, text=True)
        if done.returncode != 0:
            raise CollectError(f"aws {service} {operation} failed: {done.stderr.strip()}")
        return done.stdout

    def json(self, service: str, operation: str, *args: str) -> dict:
        return json.loads(self._call(service, operation, *args, "--output", "json") or "{}")

    def read_object(self, bucket: str, key: str) -> str:
        return self._call("s3", "cp", f"s3://{bucket}/{key}", "-")


def metric_query(name: str, namespace: str, metric: str, dimension: tuple[str, str], stat: str, period: int) -> dict:
    dimensions = [{"Name": dimension[0], "Value": dimension[1]}]
    spec = {"Namespace": namespace, "MetricName": metric, "Dimensions": dimensions}
    return {"Id": name, "MetricStat": {"Metric": spec, "Period": period, "Stat": stat}, "ReturnData": True}


def by_day(response: dict, name: str) -> dict[str, float]:
    """Daily values for one query id. A day with no data points is absent, which is not the same as zero."""
    # The CLI joins the pages of a long read, so one id can appear several times: PartialData until a last Complete.
    pages = [r for r in response["MetricDataResults"] if r["Id"] == name]
    if not pages or pages[-1].get("StatusCode") != "Complete":
        raise CollectError(f"CloudWatch returned no complete result for '{name}'")
    points = [point for page in pages for point in zip(page["Timestamps"], page["Values"], strict=True)]
    return {f"{datetime.fromisoformat(s.replace('Z', '+00:00')).astimezone(UTC):%Y-%m-%d}": v for s, v in points}


def request_days(response: dict, days: list[str]) -> dict:
    series = {env: {m: by_day(response, f"{env}_{m}") for m in ("requests", "errors", "slow")} for env in ("dev", "production")}
    if not series["dev"]["requests"] and not series["production"]["requests"]:
        raise CollectError("no request data at all: check the namespace and metric names in config.json")
    rows = []
    for day in days:
        counts = {env: series[env]["requests"].get(day) for env in series}
        slow = sum(series[env]["slow"].get(day, 0) for env in series)
        rows.append({"day": day, **{env: None if n is None else int(n) for env, n in counts.items()}, "slow": int(slow)})
    errors = sum(value for env in series for day, value in series[env]["errors"].items() if day in days)
    return {"days": rows, "server_errors": int(errors)}


def cpu_summary(response: dict, env: str) -> dict | None:
    average, peak = by_day(response, f"{env}_cpu_avg"), by_day(response, f"{env}_cpu_max")
    if not average:
        return None
    return {"average": round(sum(average.values()) / len(average), 1), "peak": round(max(peak.values()), 1)}


def alarm_summary(response: dict, prefixes: list[str]) -> dict:
    alarms = response.get("MetricAlarms", []) + response.get("CompositeAlarms", [])
    ours = [a for a in alarms if a["AlarmName"].startswith(tuple(prefixes))]
    if not ours:
        raise CollectError("no alarm matches the environment names in config.json")
    return {"total": len(ours), "ok": sum(a["StateValue"] == "OK" for a in ours)}


def is_nightly(written: str, hour: int) -> bool:
    """Backups also run before a deploy and before dev pauses. Counting those would hide a missed night."""
    return datetime.fromisoformat(written.replace("Z", "+00:00")).astimezone(UTC).hour == hour


def backup_summary(manifests: dict[str, str]) -> dict | None:
    """Every night from the first to the last counts, so a missing one shows up as one fewer verified."""
    passed = {written[:10]: "checks=passed" in text.split() for written, text in manifests.items()}
    if not passed:
        return None
    first, last = min(passed), max(passed)
    nights = (date.fromisoformat(last) - date.fromisoformat(first)).days + 1
    return {"nights": nights, "verified": sum(passed.values()), "first": first, "last": last}


def cost_total(response: dict) -> float:
    return round(sum(float(day["Total"]["UnblendedCost"]["Amount"]) for day in response["ResultsByTime"]), 2)


def load_config(path: Path) -> dict:
    if not path.exists():
        raise CollectError(f"{path} is missing: copy config.example.json and fill it in")
    text = path.read_text(encoding="utf-8")
    if "FILL_IN" in text:
        raise CollectError(f"{path} still has FILL_IN values")
    return json.loads(text)


def collect(aws: Aws, config: dict, today: date) -> dict:
    last, first = today - timedelta(days=1), today - timedelta(days=7)
    days = [str(first + timedelta(days=n)) for n in range(7)]
    queries = []
    for env, name in config["environments"].items():
        for short, key in (("requests", "requests"), ("errors", "server_errors"), ("slow", "slow_requests")):
            metric = config["metrics"][key]
            queries.append(metric_query(f"{env}_{short}", config["namespace"], metric, ("Environment", name), "Sum", 86400))
        instance = ("InstanceId", config["instance_ids"][env])
        for short, stat in (("cpu_avg", "Average"), ("cpu_max", "Maximum")):
            queries.append(metric_query(f"{env}_{short}", "AWS/EC2", "CPUUtilization", instance, stat, 86400))
    window = ["--start-time", f"{first}T00:00:00Z", "--end-time", f"{today}T00:00:00Z"]
    metrics = aws.json("cloudwatch", "get-metric-data", "--metric-data-queries", json.dumps(queries), *window)
    alarms = aws.json("cloudwatch", "describe-alarms", "--alarm-types", "MetricAlarm", "CompositeAlarm")
    period = ["--time-period", f"Start={first},End={today}", "--granularity", "DAILY", "--metrics", "UnblendedCost"]
    # Usage only: without this filter the credits that cover the bill make the total zero.
    usage_only = json.dumps({"Dimensions": {"Key": "RECORD_TYPE", "Values": ["Usage"]}})
    cost = aws.json("ce", "get-cost-and-usage", *period, "--filter", usage_only)
    backups = {}
    for env in config["environments"]:
        bucket, prefix = config["backup_bucket"][env], config["backup_prefix"][env]
        listing = aws.json("s3api", "list-objects-v2", "--bucket", bucket, "--prefix", prefix)
        manifests = [o for o in listing.get("Contents", []) if o["Key"].endswith(config["manifest_suffix"])]
        keys = {o["LastModified"]: o["Key"] for o in manifests if is_nightly(o["LastModified"], config["nightly_hour_utc"])}
        backups[env] = backup_summary({written: aws.read_object(bucket, key) for written, key in keys.items()})
    return {
        "read_on": str(today),
        "source": "collected",
        "source_note": "Written by scripts/scorecard/collect.py from CloudWatch, Cost Explorer and S3.",
        "period": {"first_day": str(first), "last_day": str(last)},
        "requests": request_days(metrics, days),
        "cpu_percent": {env: cpu_summary(metrics, env) for env in config["environments"]},
        "alarms": alarm_summary(alarms, list(config["environments"].values())),
        "backups_verified": backups,
        "cost_usd": {"period_total": cost_total(cost)},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write a dated scorecard snapshot from AWS (read-only)")
    parser.add_argument("--config", type=Path, default=HERE / "config.json")
    parser.add_argument("--profile", help="AWS CLI profile; use a read-only one")
    parser.add_argument("--out", type=Path, default=HERE / "snapshots")
    args = parser.parse_args(argv)
    today = datetime.now(UTC).date()
    try:
        config = load_config(args.config)
        snapshot = collect(Aws(config["region"], args.profile), config, today)
    except CollectError as err:
        print(f"ERROR {err}", file=sys.stderr)
        return 1
    path = args.out / f"{today}.json"
    path.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {path}. Review it, then run render.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Offline tests. The AWS responses here are made up to match the documented shapes; none came from a real account."""

import contextlib
import copy
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import collect
import render

SNAP = json.loads((render.SNAPSHOTS / "2026-12-14.json").read_text(encoding="utf-8"))
CONFIG = json.loads((collect.HERE / "config.example.json").read_text().replace("FILL_IN", "x"))


def quiet(function, *args):
    err = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        return function(*args), err.getvalue()


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        for page in (render.FUTIN, render.README, render.CAPACITY):
            (self.root / page).parent.mkdir(parents=True, exist_ok=True)
            (self.root / page).write_text((render.ROOT / page).read_text(encoding="utf-8"), encoding="utf-8")

    def check(self, *extra):
        return quiet(render.main, ["--root", str(self.root), "--check", "--today", "2026-12-26", *extra])

    def edit(self, page, old, new):
        path = self.root / page
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_committed_pages_agree_with_the_snapshot(self):
        self.assertEqual(self.check(), (0, ""))

    def test_an_edited_table_fails_and_rendering_repairs_it(self):
        self.edit(render.FUTIN, "| 2026-12-15 | no data | 350 | 2 |", "| 2026-12-15 | no data | 950 | 2 |")
        code, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("stale", err)
        self.assertEqual(quiet(render.main, ["--root", str(self.root)])[0], 0)
        self.assertEqual(self.check()[0], 0)

    def test_an_old_figure_in_a_sentence_is_found(self):
        self.edit(render.README, "1,109 requests, 0 server errors", "1,000 requests, 0 server errors")
        code, err = self.check()
        self.assertEqual(code, 1)
        self.assertIn("1,000 requests", err)

    def test_an_old_snapshot_fails_only_past_the_limit(self):
        self.assertEqual(self.check("--max-age", "6")[0], 0)
        self.assertEqual(self.check("--max-age", "5")[0], 1)

    def test_missing_markers_are_an_error(self):
        self.edit(render.README, "<!-- /scorecard:summary -->", "")
        self.assertEqual(self.check()[0], 1)

    def test_values_that_were_not_read_are_not_shown_as_zero(self):
        snap = copy.deepcopy(SNAP)
        snap["cpu_percent"]["dev"] = snap["backups_verified"]["dev"] = None
        self.assertEqual(render.summary_table(snap).count("not read"), 2)


def metric_response(values):
    ids = [f"{env}_{m}" for env in ("dev", "production") for m in ("requests", "errors", "slow", "cpu_avg", "cpu_max")]
    results = []
    for name in ids:
        points = values.get(name, {})
        stamps = [f"{day}T00:00:00+00:00" for day in points]
        results.append({"Id": name, "StatusCode": "Complete", "Timestamps": stamps, "Values": list(points.values())})
    return {"MetricDataResults": results}


class CollectTests(unittest.TestCase):
    def test_a_whole_run_produces_a_snapshot_render_accepts(self):
        metrics = metric_response(
            {
                "dev_requests": {"2026-12-18": 10.0, "2026-12-19": 5.0},
                "production_requests": {"2026-12-19": 85.0},
                "production_slow": {"2026-12-19": 2.0},
                "dev_cpu_avg": {"2026-12-18": 2.0, "2026-12-19": 4.0},
                "dev_cpu_max": {"2026-12-18": 20.0, "2026-12-19": 9.0},
            }
        )
        replies = {
            "get-metric-data": metrics,
            "describe-alarms": {
                "MetricAlarms": [
                    {"AlarmName": "pickup-football-dev-a", "StateValue": "OK"},
                    {"AlarmName": "pickup-football-prod-a", "StateValue": "ALARM"},
                    {"AlarmName": "something-else", "StateValue": "ALARM"},
                ]
            },
            "get-cost-and-usage": {"ResultsByTime": [{"Total": {"UnblendedCost": {"Amount": "0.981"}}}] * 2},
            "list-objects-v2": {"Contents": [{"LastModified": "2026-12-19T03:15:09+00:00", "Key": "a/x"}]},
        }

        def fake(command, **_):
            body = "db=x\nchecks=passed\n" if command[2] == "cp" else json.dumps(replies[command[2]])
            return SimpleNamespace(returncode=0, stdout=body, stderr="")

        snap = collect.collect(collect.Aws("us-east-2", None, fake), CONFIG, date(2026, 12, 20))
        self.assertEqual(snap["period"], {"first_day": "2026-12-13", "last_day": "2026-12-19"})
        self.assertEqual(len(snap["requests"]["days"]), 7)
        self.assertIsNone(snap["requests"]["days"][0]["dev"])
        self.assertEqual(snap["cpu_percent"], {"dev": {"average": 3.0, "peak": 20.0}, "production": None})
        self.assertEqual(snap["alarms"], {"total": 2, "ok": 1})
        self.assertEqual(snap["cost_usd"]["period_total"], 1.96)
        self.assertIn("| Requests | 100 (dev 15, production 85) |", render.summary_table(snap))
        self.assertIn("98.0%", render.summary_table(snap))

    def test_only_read_operations_are_allowed(self):
        aws = collect.Aws("us-east-2", None, run=lambda *a, **k: self.fail("must not run"))
        with self.assertRaisesRegex(collect.CollectError, "refusing"):
            aws.json("ec2", "stop-instances")

    def test_a_long_read_split_into_pages_is_joined(self):
        pages = [("PartialData", "2026-12-19", 2.0), ("Complete", "2026-12-18", 1.0)]
        results = [{"Id": "x", "StatusCode": s, "Timestamps": [f"{d}T00:00:00+00:00"], "Values": [v]} for s, d, v in pages]
        self.assertEqual(collect.by_day({"MetricDataResults": results}, "x"), {"2026-12-19": 2.0, "2026-12-18": 1.0})
        with self.assertRaisesRegex(collect.CollectError, "no complete result"):
            collect.by_day({"MetricDataResults": results[:1]}, "x")

    def test_wrong_metric_names_are_an_error_not_zero_traffic(self):
        with self.assertRaisesRegex(collect.CollectError, "no request data"):
            collect.request_days(metric_response({}), ["2026-12-19"])

    def test_a_missed_night_is_not_hidden(self):
        ok, bad = "checks=passed", "checks=failed"
        nights = {"2026-12-01T03:15:00+00:00": ok, "2026-12-02T03:15:00+00:00": bad, "2026-12-04T03:15:00+00:00": ok}
        expected = {"nights": 4, "verified": 2, "first": "2026-12-01", "last": "2026-12-04"}
        self.assertEqual(collect.backup_summary(nights), expected)
        self.assertFalse(collect.is_nightly("2026-12-03T14:00:00+00:00", 3))

    def test_an_unfilled_config_is_refused(self):
        with self.assertRaisesRegex(collect.CollectError, "FILL_IN"):
            collect.load_config(collect.HERE / "config.example.json")


if __name__ == "__main__":
    unittest.main()

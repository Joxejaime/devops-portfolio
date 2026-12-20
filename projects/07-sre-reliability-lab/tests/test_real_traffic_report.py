import contextlib
import copy
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("real_traffic_report", ROOT / "scripts" / "real_traffic_report.py")
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


class RealTrafficReportTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(report.DATA.read_text(encoding="utf-8"))

    def run_main(self, *argv):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return report.main(list(argv))

    def test_committed_report_is_up_to_date(self):
        self.assertEqual(self.run_main("--check"), 0)

    def test_every_published_total_is_enforced(self):
        for key in self.data["published_totals"]:
            broken = copy.deepcopy(self.data)
            broken["published_totals"][key] += 1
            with self.subTest(total=key), self.assertRaisesRegex(report.DataError, key):
                report.render(broken)

    def test_a_changed_day_is_rejected_and_nothing_is_written(self):
        self.data["days"][0]["dev"] += 1
        folder = Path(tempfile.mkdtemp())
        (folder / "data.json").write_text(json.dumps(self.data))
        self.assertEqual(self.run_main("--data", str(folder / "data.json"), "-o", str(folder / "out.md")), 1)
        self.assertFalse((folder / "out.md").exists())

    def test_a_changed_bucket_is_rejected(self):
        for column in (1, 2, 3):
            broken = copy.deepcopy(self.data)
            broken["buckets"]["production"][0][column] += 1
            with self.subTest(column=column), self.assertRaisesRegex(report.DataError, "bucket"):
                report.render(broken)

    def test_windows_below_the_minimum_are_not_judged(self):
        self.data["buckets"] = {"dev": [["2026-12-07T01:00Z", 4, 4, 0], ["2026-12-07T02:00Z", 5, 1, 0]], "production": []}
        traffic = report.Traffic(self.data, "dev")
        self.assertEqual(traffic.worst_slow({"5m": 5}, "5m"), (0.2, 1, 5, "2026-12-07 02:05"))
        self.assertAlmostEqual(traffic.judged({"5m": 5}, "5m"), 1 / 2016)
        self.assertEqual(traffic.window(24, "6h"), (9, 5))

    def test_check_notices_an_edited_report(self):
        out = Path(tempfile.mkdtemp()) / "out.md"
        self.assertEqual(self.run_main("-o", str(out)), 0)
        self.assertEqual(self.run_main("-o", str(out), "--check"), 0)
        out.write_text(out.read_text(encoding="utf-8").replace("4,584", "9,584"), encoding="utf-8")
        self.assertEqual(self.run_main("-o", str(out), "--check"), 1)

    def test_rule_of_three_is_close_to_the_exact_bound(self):
        exact = 1 - 0.05 ** (1 / 4584)
        self.assertAlmostEqual(report.zero_failure_bound(4584), exact, places=5)

    def test_failures_to_cross_must_exceed_the_threshold(self):
        self.assertEqual(report.failures_to_cross(4, 0.072), 1)
        self.assertEqual(report.failures_to_cross(100, 0.03), 4)  # 3 of 100 only meets 3%
        self.assertEqual(report.failures_to_cross(0.5, 0.072), 1)

    def test_futin_alarms_match_the_published_thresholds(self):
        budget = 1 - self.data["slo"]["availability_percent"] / 100
        self.assertEqual([round(p.burn_rate * budget, 4) for p in report.FUTIN_ALARMS], [0.072, 0.03])


if __name__ == "__main__":
    unittest.main()

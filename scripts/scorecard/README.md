# Living scorecard

The measured tables on the [FutIn page](../../showcase/4-fut-in.md) and the [main README](../../README.md) are generated from a dated
JSON snapshot instead of being edited by hand.

| File | What it does | Status |
|---|---|---|
| `snapshots/YYYY-MM-DD.json` | The numbers, and the date they were read from AWS | 2026-12-20 was collected. 2026-12-14 was copied by hand from the FutIn page; its daily request counts matched a later direct read |
| `render.py` | Rewrites the tables, and checks figures repeated in sentences | Tested; runs in CI |
| `collect.py` | Reads CloudWatch, Cost Explorer and S3 and writes a new snapshot | First run on 2026-12-20, through a read-only role. Tested offline on made-up responses |

## What CI checks

`render.py --check --max-age 30` fails when a table does not match the newest snapshot, when a sentence repeats a figure that no snapshot holds, or
when the snapshot is more than 30 days old. It also runs weekly, so the numbers cannot go stale without a red check.

Not every number is covered. Uptime, total cost since launch, drills and test counts are still written by hand, and a sentence
phrased in a new way can get past the check. A figure from an older snapshot is accepted, so sentences must say which week they mean.
Cost Explorer is also about a day behind, so the newest day's cost is usually incomplete.

## Refreshing the numbers

```bash
cp scripts/scorecard/config.example.json scripts/scorecard/config.json   # fill it in; git ignores it
python3 scripts/scorecard/collect.py --profile <read-only profile>
python3 scripts/scorecard/render.py      # rewrites the tables and lists sentences to fix by hand
```

The profile needs only `cloudwatch:GetMetricData`, `cloudwatch:DescribeAlarms`, `ce:GetCostAndUsage`, `s3:ListBucket` on the backup
buckets and `s3:GetObject` on the manifests only, so it cannot read a database dump. `collect.py` refuses any other AWS operation. Each run makes one Cost Explorer request, which AWS
bills. Snapshots hold counts and dates, never account ids, instance ids or bucket names.

```bash
cd scripts/scorecard && python3 -m unittest test_scorecard
```

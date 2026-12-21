# FutIn drills: a lost dev server rebuilt four ways

**Status: applied in FutIn, adjusted, defects found and fixed. After the fixes, both recovery paths passed once.** These were
FutIn's own game days, run on its dev server in its own AWS account. FutIn ran them and wrote the logs (private repository);
these are its numbers, summarised. No production server was touched.

On 2026-12-21 (UTC; the evening of 2026-12-20 local), FutIn ran the same failure four times. Each time it terminated the dev
server, rebuilt it with Terraform and brought the service and its data back. The runs make two comparisons, each with and
without Ansible:

| | Without Ansible: FutIn's own scripts | With Ansible: FutIn's runbook |
|---|---|---|
| **Before the changes** (CPU credits in standard mode, the original runbook) | Run 1 | Run 2: **failed** |
| **After the changes** (CPU credits in unlimited mode, the fixed runbook) | Run 3 | Run 4 |

- **The scripts path** has three steps, each started by hand: the infrastructure apply, a re-run of the latest green CI
  pipeline to redeploy, and `restore-latest`.
- **The Ansible path** has two steps: the infrastructure apply, then FutIn's runbook, run on the server itself through
  SSM Run Command. That is the [local mode](../ansible/inventory/local.yml) described in this project. The runbook's
  `baseline` and `docker` roles are this project's. Its `app`, `restore` and `verify` roles are FutIn's own, built on the same
  design, including the restore guard that failed in run 2.

These were the first times the roles ran against a real rebuilt server in a game day. Before that, they had run in CI on
containers and in [my AWS drill](dev-host-drill.md), on an app that does not seed any data.

## Results

Times are minutes after the server was terminated. One run each, so each column is a sample of one.

| | 1 · Scripts, before | 2 · Ansible, before | 3 · Scripts, after | 4 · Ansible, after |
|---|---|---|---|---|
| CPU credits | Standard, started near zero | Standard, at zero: CPU held at 10% | Unlimited: not throttled | Unlimited: not throttled |
| Alarm fired (target 2:00) | 2:59 | 3:00 | 2:16 | 2:22 |
| Health answers again | about 13 | 20:19 | 11:11 | 7:10 |
| Correct data back and checked | 15:32 | 36:34, only after 2 manual restores | 12:52 | 7:50 |
| Tables matching the backup | 19 of 19 | 19 of 19, after the manual fixes | 19 of 19, checked twice | 19 of 19, also checked outside the runbook |
| Data lost (time since the last backup) | 49 s | 62 s | 2:40 | 66 s |
| Started by hand | 3 | 2 | 3 | 2 |
| Manual fixes | 0 | 2 | 0 | 0 |
| Infrastructure drift afterwards | None | None | None | None |
| Second run | Data still matches | Data left alone | Data still matches | Data left alone, verify passed |

## What the four runs show

- **The CPU setting alone helped the scripts a little** (runs 1 and 3): data back at 12:52 instead of 15:32.
- **After the changes, the Ansible path was faster than the scripts** (runs 3 and 4): 7:50 against 12:52 until the data
  was checked. Most of that gap is the redeploy, not Ansible. The scripts path re-runs the whole CI pipeline, which took 6:29.
  The runbook deploys the image that was already built, in 41 s. A deploy-only workflow would give the scripts much of the
  same gain without Ansible. FutIn has not tried one.
- **Before the changes, Ansible was the worse path** (runs 1 and 2). Its restore skipped itself, and its server ran at a
  throttled 10% CPU.

So these runs do not show that Ansible makes recovery faster. They show that the runbook, once fixed, recovers correctly with
no manual fix, in one step fewer than the scripts.

## What went wrong in run 2

1. **The restore skipped itself and still reported success.** Like this project's `restore` role, FutIn's skipped the restore when
   the database already held data. On dev, the app seeds demo accounts into an empty database when it starts, so the guard saw 12
   users (the backup had 21), skipped the restore and finished with `failed=0`. Health passed and the alarm cleared on the wrong data.
   Only a row-count comparison with the backup's manifest caught it.
2. **A backup of wrong data became the newest one.** A backup taken to check the data captured the demo data. "Restore the newest
   backup" then restored that one, so the first manual fix changed nothing. The second fix restored the pre-failure backup by name.
3. **About 8 of the runbook's 14 minutes went on waiting and installing.** It waited 4:19 for first boot to finish and spent 3:54
   installing `ansible-core`, both on a CPU held at 10%. In run 4 the same two steps took 17 s and 59 s.
4. **No time per task.** The runbook printed no per-task timings, so where the remaining minutes went was not known.

## The fixes

**FutIn's own fixes, in its code:**
- Its restore guard counts real users only, so seeded demo accounts no longer make a new database look in use.
- Its verify step compares row counts with the backup.
- The backup to restore can be named.
- The runbook logs every task with a timestamp.
- The dev server runs in unlimited CPU credit mode.

The Ansible run after the fixes (run 4) used all of them except naming a backup: it ran with default inputs, which restore
the newest backup. The scripts run after the fixes (run 3) did name its backup, for both of its restores.

**Fixes in this project's roles (done on 2026-12-21, proven in CI on containers, not run in FutIn or on AWS):**
- Before skipping, `restore` compares the data it would keep with the newest snapshot. If any table has fewer rows, the run
  stops and says why. A skip that goes ahead prints `RESTORE SKIPPED` with the comparison.
- `verify` requires at least the row counts of the snapshot just restored (or the newest).
- `-e restore_snapshot=NAME` restores only that snapshot, so a newer snapshot of wrong data can be passed over.
- `profile_tasks` prints every task's time.

Molecule replays run 2's two defects on every change. It leaves less data than the snapshot holds and requires the run to stop.
Then it snapshots that wrong data and requires the named restore to bring back the right one.

FutIn fixed the guard its own way, by counting real users. This project compares row counts instead, because the orders
service has no demo accounts to leave out.

## What is still open

- **The app reports healthy before its data is back:** about 25 s early in run 4, about 1 minute early in run 3. Meanwhile it
  serves demo data. Health is not a sign that the data is right, so MTTR, not RTO, is the honest figure.
- **Detection missed its target in every run:** 2:16 at best, against 2:00. These times come from a probe added to dev for the
  drills, which checked every minute (it is off now). Production then probed every 5 minutes and alarmed after 2 failures in a row, so
  it would have taken about 10 minutes to detect the same failure, by design. The faster setting was applied to production
  later on 2026-12-21: a probe every minute, one retry after 5 s, an alarm on one failed run. Its detection time is not measured.
- **Recovery still needs manual starts:** two for Ansible, three for the scripts.
- **Not fixed in this project's roles:** a seeded database with *more* rows than the snapshot would still pass the comparison, and
  nothing stops a snapshot of wrong data from being taken.

## What this does not prove

- That Ansible made recovery faster. Between the two comparisons the CPU setting changed. Within the second, the redeploy step
  differs. And each result is a single run.
- Production. The drills ran on dev only. Dev's database is small, and production does not seed demo data.
- A real failure's data loss. A real failure would restore the nightly backup, which can be up to 24 hours old, rather than one
  taken minutes before.

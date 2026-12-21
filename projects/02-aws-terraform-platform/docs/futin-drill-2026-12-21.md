# FutIn drill: a lost dev server rebuilt by FutIn's Ansible runbook

**Status: applied in FutIn, adjusted, defects found and fixed; the rerun passed once.** These were FutIn's own game days, on its
dev server only, in its own AWS account. FutIn ran them and wrote the logs (private repository); these are its numbers, summarised.
No production server was touched.

On 2026-12-21 (UTC; the evening of 2026-12-20 local), FutIn ran the same failure three times. Each time it terminated the dev
server, rebuilt it with Terraform and brought the service and its data back:

- **Drill A** used FutIn's own shell scripts.
- **Drill B** used FutIn's Ansible runbook, run on the server itself through SSM Run Command, the
  [local mode](../ansible/inventory/local.yml) described in this project. Its `baseline` and `docker` roles are this project's.
  Its `app`, `restore` and `verify` roles are FutIn's own, built on the same design, including the restore guard that failed. It
  **did not pass.**
- **The rerun of drill B**, after the fixes below, **passed**.

These were the first times the roles ran against a real rebuilt server in a game day. Before that, they had run in CI on containers and in
[my AWS drill](dev-host-drill.md), on an app that does not seed any data.

## Results

Times are minutes after the server was terminated. One run each, so each column is a sample of one.

| | Drill A (scripts) | Drill B (Ansible), first attempt | Drill B rerun (Ansible, fixed) |
|---|---|---|---|
| Alarm fired | 2:59 | 3:00 | 2:22 (target 2:00, still missed) |
| Health answers again | about 13 | 20:19 | 7:10 |
| Correct data back and checked | 15:32 | 36:34, only after 2 manual restores | 7:50 |
| Tables matching the backup | 19 of 19 | 19 of 19, after the manual fixes | 19 of 19, also checked outside the runbook |
| Data lost (time since the last backup) | 49 s | 62 s | 66 s |
| Started by hand | 3 | 1, plus 2 manual fixes | 2, no fixes or retries |
| Infrastructure drift afterwards | None | None | None |
| Second run | Counts unchanged | Data left alone | Data left alone, verify passed |
| Server's CPU credits | Standard mode, started near zero | Standard mode, at zero: CPU held at 10% | Unlimited mode: not throttled |

**The rerun was about twice as fast as drill A, but not because of Ansible alone.** Drill A ran with CPU credits in standard mode and
the rerun in unlimited mode. In the first attempt, under throttling, first boot took about six minutes; in the rerun it had finished
about 70 s after launch. Part of the gain is the CPU setting. How much is not known: drill A has not been rerun in unlimited mode.

In the rerun the runbook took 2:58 on the server: 17 s waiting for first boot, 59 s installing `ansible-core`, and the rest in the
playbook.

## What went wrong in the first attempt

1. **The restore skipped itself and still reported success.** Like this project's `restore` role, FutIn's skipped the restore when
   the database already held data. On dev, the app seeds demo accounts into an empty database when it starts, so the guard saw 12
   users (the backup had 21), skipped the restore and finished with `failed=0`. Health passed and the alarm cleared on the wrong data.
   Only a row-count comparison with the backup's manifest caught it.
2. **A backup of wrong data became the newest one.** A backup taken to check the data captured the demo data. "Restore the newest
   backup" then restored that one, so the first manual fix changed nothing. The second fix restored the pre-failure backup by name.
3. **About 8 of the runbook's 14 minutes went on waiting and installing.** It waited 4:19 for first boot to finish and spent 3:54
   installing `ansible-core`, both on a CPU held at 10%.
4. **No time per task.** The runbook printed no per-task timings, so where the remaining minutes went was not known.

## The fixes

**FutIn's own fixes (proven by the rerun):**
- Its restore guard counts real users only, so seeded demo accounts no longer make a new database look in use.
- Its verify step compares row counts with the backup.
- The backup to restore can be chosen explicitly.
- The runbook prints per-task timings.
- The dev server runs in unlimited CPU credit mode.

**Fixes in this project's roles (done on 2026-12-21, proven in CI on containers, not run in FutIn or on AWS):**
- Before skipping, `restore` compares the data it would keep with the newest snapshot. If any table has fewer rows, the run
  stops and says why. A skip that goes ahead prints `RESTORE SKIPPED` with the comparison.
- `verify` requires at least the row counts of the snapshot just restored (or the newest).
- `-e restore_snapshot=NAME` restores only that snapshot, so a newer snapshot of wrong data can be passed over.
- `profile_tasks` prints every task's time.

Molecule replays the first attempt's two defects on every change. It leaves less data than the snapshot holds and requires the run
to stop. Then it snapshots that wrong data and requires the named restore to bring back the right one.

FutIn fixed the guard its own way, by counting real users. This project compares row counts instead, because the orders service
has no demo accounts to leave out.

## What is still open

- **The app reports healthy before its data is back.** In the rerun, `/health` answered about 25 s before the restore finished, and
  the app served demo data meanwhile. Health is not a sign that the data is right, so MTTR, not RTO, is the honest figure.
- **Detection missed its target:** 2:22 against 2:00.
- **Recovery still needs two manual starts:** one for the infrastructure and one for the runbook.
- **Not fixed in this project's roles:** a seeded database with *more* rows than the snapshot would still pass the comparison, and
  nothing stops a snapshot of wrong data from being taken.

## What this does not prove

- That Ansible made recovery faster: the CPU setting changed between the drills, and each result is a single run.
- Production: the drills ran on dev only. Dev's database is small, and production does not seed demo data.
- A real failure's data loss: a real failure would restore the nightly backup, which can be up to 24 hours old, rather than one
  taken minutes before.

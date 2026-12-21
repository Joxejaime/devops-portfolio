# FutIn drill: a lost dev server rebuilt by FutIn's Ansible runbook (did not pass)

**Status: run once in a drill, defects found, fixes in progress.** This was FutIn's own game day, on its dev server only, in
its own AWS account. FutIn ran it and wrote the audit (private repository); these are its numbers, summarised. No production
server was touched.

On 2026-12-21 (UTC; the evening of 2026-12-20 local), FutIn ran the same failure twice: it terminated the dev server, rebuilt it
with Terraform and brought the service and its data back.

- **Drill A** used FutIn's own shell scripts.
- **Drill B** used FutIn's Ansible runbook, run on the server itself through SSM Run Command, the
  [local mode](../ansible/inventory/local.yml) described in this project. Its `baseline` and `docker` roles are this project's.
  Its `app`, `restore` and `verify` roles are FutIn's own, built on the same design, including the restore guard that caused the failure.

This is the first time these roles ran against a real rebuilt server in a game day. Before it, they had run in CI on containers and in
[my AWS drill](dev-host-drill.md), on an app that does not seed any data.

## Results

Times are minutes after the server was terminated.

| | Drill A (scripts) | Drill B (Ansible) |
|---|---|---|
| Alarm fired | 2:59 | 3:00 |
| Health answers again | about 13 | 20:19 |
| Correct data back | 14:11, first try | **Not restored by the runbook.** Correct only at 34:23, after 2 manual restores |
| Data checked | 15:32, 19 of 19 tables match | 36:34, 19 of 19 tables match, only after the manual fixes |
| Data lost (time since the last backup) | 49 s | 62 s |
| Infrastructure drift afterwards | None | None |
| Second run | Counts unchanged | Data left alone; 1 change (the deploy always reports one) |

**These timings are not a fair speed comparison.** Both rebuilt servers ran out of CPU credits. During drill B the credit balance
stayed at about zero and CPU was pinned at 10% (the baseline for that server size) for the whole run. Drill A's server also started
with almost no credits. Every duration above is inflated by an unknown amount. Both drills need to be rerun on a server with
enough credits. Nothing here shows that Ansible is faster or slower than the scripts.

## What went wrong in drill B

1. **The restore skipped itself and still reported success.** Like this project's `restore` role, FutIn's skips the restore when the
   database already holds data. On dev, the app seeds demo accounts into an empty database when it starts, so the guard saw 12 users
   (the backup had 21), skipped the restore and finished with `failed=0`. Health passed and the alarm cleared on the wrong data. Only
   a row-count comparison with the backup's manifest caught it.
2. **A backup of wrong data became the newest one.** A backup taken to check the data captured the demo data. "Restore the newest
   backup" then restored that one, so the first manual fix changed nothing. The second fix restored the pre-failure backup by name.
3. **About 8 of the runbook's 14 minutes went on waiting and installing.** It waited 4:19 for first boot to finish and spent 3:54
   installing `ansible-core` on the server. In my AWS drill, Ansible ran from my machine and the wait was 5 s.
4. **No time per task.** The runbook printed no per-task timings, so where the remaining minutes went is not known.

## What held

- The alarm fired at 3:00 in both drills, and less than 1 minute of data would have been lost (49 s and 62 s).
- Terraform rebuilt the server with no drift afterwards.
- The second Ansible run left the data alone.

## What is being fixed

**FutIn's fixes (in progress):**
- Not skipping the restore on a freshly rebuilt server.
- Checking row counts against the backup's manifest.
- Choosing the backup to restore explicitly.
- Per-task timings.
- Enough CPU credits for drills.

**Fixes in this project's roles (done on 2026-12-21, proven in CI on containers, not yet on AWS or in FutIn):**
- Before skipping, `restore` compares the data it would keep with the newest snapshot. If any table has fewer rows, the run
  stops and says why. A skip that goes ahead prints `RESTORE SKIPPED` with the comparison.
- `verify` requires at least the row counts of the snapshot just restored (or the newest).
- `-e restore_snapshot=NAME` restores only that snapshot, so a newer snapshot of wrong data can be passed over.
- `profile_tasks` prints every task's time.

Molecule replays the drill's two defects on every change: it leaves less data than the snapshot holds and requires the run to
stop, then snapshots that wrong data and requires the named restore to bring back the right one. Not fixed: a seeded database
with more rows than the snapshot would still pass the comparison, and nothing stops a snapshot of wrong data from being taken.

FutIn's status stays "defects found, fixes in progress" until its rerun passes.

## What this does not prove

That the Ansible runbook recovers FutIn correctly: it did not, without manual help. Recovery speed: both runs were CPU-throttled.
Production: the drill ran on dev only, and production does not seed demo data.

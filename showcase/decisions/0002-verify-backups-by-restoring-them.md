# 0002. Restore every backup before it is uploaded

**Status:** accepted (every manifest from 2026-12-06 to 2026-12-14 reads `checks=passed`; one exception by design, below).

## Context
A backup that has never been restored is an assumption. FutIn's database holds real accounts, so a backup job that exits 0
is not enough evidence. This is the idea behind project [08](../../projects/08-disaster-recovery-autopilot/README.md), carried onto
the real server as shell scripts.

## Decision
Each backup is restored into a scratch database and checked against its SHA-256 and exact row counts recorded when it was
taken, and only then uploaded to S3. A backup of live data that fails its integrity checks is refused. `restore.sh` runs the
same drill before it replaces anything. A backup also runs before every deploy and before dev pauses itself.

## Alternatives
- **Compare the restored copy with the live database.** This was the first version, and it was wrong: the live database
  changes whenever anyone uses the app, so a backup that restored but held wrong data would have passed. The comparison
  now uses counts recorded at backup time.

## Consequences
- When read on 2026-12-14, all 32 nightly backups still in S3 on dev and 4 of 4 on production were present, and every manifest since 2026-12-06 (51 on dev, 28 on production) reads `checks=passed`.
- One kind of backup is not checked, by design: before a restore replaces the live data, `restore.sh` keeps a safety copy of
  it without the data checks, because that data may be the broken data. The copy is named `-suspect` and its manifest reads
  `checks=skipped`. When read on 2026-12-23, dev had 8 of these, all dated 2026-12-20 or 2026-12-21, the days of the recovery
  drills (I did not match each one to a drill run), and production had none.
- A restore drill on production (2026-12-14): checksum matched, data checks clean, 19 of 19 table counts matched, restore
  in 2 s, whole drill in 12 s, live data untouched. That is a small database, so the timing says the mechanism works, not
  how long a large restore takes.
- The pre-deploy backup stopped two production deploys on 2026-12-10 because the script could not read a settings file. That
  was the backup doing its job and also a bug in the backup; both are in the
  [postmortem](../evidence/postmortem-2026-12-10-production-bring-up.md).

## What would change it
Nightly backups mean up to about a day of data could be lost. If that stops being acceptable, the answer is point-in-time
recovery, which means moving to RDS (see 0001 and the capacity model), not more frequent dumps.

# Postmortem: production bring-up, 2026-12-10

**Status:** written 2026-12-14 from AWS alarm history, EC2 launch time, the GitHub Actions job times of the private
repository and its commit history. No user was affected: production held no accounts until the closed test's data was
copied in on 2026-12-11 at 03:23 UTC. **Corrected on 2026-12-20:** the first version said production's CPU credits ran out. They did not; see
"What did not work". This is a blameless write-up of what the new monitoring and the first deploys did on
production's first day, not of an outage.

## Summary

Production (`pickup-football-prod`, a `t3.micro` like dev) was created by a Terraform apply on 2026-12-10. Three alarms
fired within the first four hours, all while nobody used it: `app-down` for 25 minutes, `cpu-credits-low` for 55 minutes
and `backup-missing` for 3 hours. Two later deploys failed before they touched the running release. The fourth deploy
succeeded at 22:06 UTC and production has deployed from `main` since.

## Timeline (UTC, 2026-12-10)

| Time | Event | Source |
|---|---|---|
| 20:19 | The production instance is launched by the apply | EC2 launch time |
| 20:20 | `app-down` goes to `ALARM`: the 5-minute probe finds no site yet, because nothing is deployed | Alarm history |
| 20:31 | `cpu-credits-low` goes to `ALARM` | Alarm history |
| 20:39 to 20:43 | First deploy to production runs and succeeds | Actions job |
| 20:45 | `app-down` returns to `OK` (probes fail from 20:15 to 20:35 and pass from 20:40; the alarm needs consecutive passes) | Alarm history, probe metric |
| 20:50 | `backup-missing` goes to `ALARM`: no verified backup has reached S3 yet | Alarm history |
| 21:26 | `cpu-credits-low` returns to `OK` | Alarm history |
| 21:39 | Second deploy fails at the pre-deploy backup step | Actions job |
| 21:53 | Third deploy fails at the same step | Actions job |
| 22:05 to 22:06 | Fourth deploy succeeds | Actions job |
| 22:06 | First verified backup on production (the pre-deploy backup of that deploy) | Backup manifest |
| 23:50 | `backup-missing` returns to `OK` | Alarm history |

Route 53's health check averaged 91.2% healthy for the day, which is the 20 minutes between launch and the first deploy.

## What the failed deploys were

Both stopped at the backup that runs before every deploy. The script loaded the server's settings file as shell code,
and the sender address `FutIn <no-reply@futin.app>` (spaces, `<` and `>`) is a syntax error there. After the first fix,
the second failure showed that the pre-deploy backup ran the old scripts already on the server, because the fixed ones
arrive with the deploy that runs after it. Neither deploy reached the step that replaces the running release, so the
first release kept serving.

## What worked

- The monitoring was live before the first deploy: the first alarm fired one minute after the instance existed.
- The pre-deploy backup stopped a deploy it did not trust, instead of letting it continue.
- Every fix was made in code and covered by CI, not patched on the server.

## What did not work

- `cpu-credits-low` was a false alarm. A new T3 server starts with 0 CPU credits and earns them over time. The five-minute balance
  (CloudWatch, read 2026-12-20) starts at 0 at 20:20 and only rises, passing the alarm's threshold of 10 at about 21:25; the alarm
  cleared at 21:26. I first read the daily minimum of 0.0 as credits running out, without looking at the shape of the curve. Any new
  server will raise this alarm in its first hour.
- The two deploys failed on a problem CI could have caught: CI's stack drill used a plain sender address, not one with
  spaces and angle brackets like production's.
- `backup-missing` stayed in `ALARM` until 23:50, nearly two hours after the first verified backup at 22:06. I have not
  worked out why it took that long to clear.

## Changes made

| Change | Where |
|---|---|
| The backup scripts read the server's settings file as plain text, so a sender address cannot break them | Private repository, 2026-12-10 ("Read the server's .env as text in the backup scripts") |
| The deploy unpacks the release's own backup scripts before taking the pre-deploy backup | Private repository, 2026-12-10 ("Run the pre-deploy backup with the release's own scripts") |
| The CI stack drill uses a sender address shaped like production's | Same changes |

## Open

- How to stop `cpu-credits-low` firing on every new server, for example by ignoring the first 90 minutes after launch. Not decided.
- Whether the first hour's alarms should be silenced for a new environment. I have not done it on purpose: a real failure
  during bring-up would be hidden too.

Back to the [FutIn page](../4-fut-in.md).

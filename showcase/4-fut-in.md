# FutIn: a real product on AWS

*Reading order: **FutIn** → [1 · Delivery platform](1-delivery-platform.md) → [2 · Reliability and recovery](2-reliability-and-recovery.md) → [3 · Developer platform](3-developer-platform.md) · [Portfolio home](../README.md)*

This is the first page to read: the portfolio's practices on a deployed product. This page holds the full evidence, strongest
first: the measured numbers, the drill on the real server, what CI and the first deploy caught, and then what is not
yet proven.

**FutIn** (formerly Juega App) is a free iOS and Android app that organizes pickup football matches. I co-founded it and own
development and operations; my partner owns marketing and sales. This page is about the operations side, which is the
work I want to do: the AWS platform, the delivery pipeline, the monitoring, the backups and the drills. The app's own
features are described at the [end of the page](#the-product-behind-it).

It is **live and running** on an AWS EC2 instance that I created and configured myself, with Terraform adapted from
component 02, and every push to `dev` is deployed to it by GitHub Actions. Test users are using it now (a closed test,
not a public release). `dev` is the test environment, and `main` is production at https://futin.app (applied on 2026-12-10; it holds the closed test's accounts, copied from dev, and the Google Play
closed-test build points at it); CI runs on both. The Android app is in Google Play's closed test with 12 testers (since 2026-12-11); the iPhone app waits on an Apple developer account. The source is in a private repository because the app is headed to the App Store and Google Play; the
architecture and the decisions are public here, and the source is available on request for hiring processes.

![FutIn architecture: clients reach Caddy, the API and PostgreSQL on one EC2 host per environment (dev and production); GitHub Actions pushes to ECR through OIDC and deploys over SSM; nightly backups go to S3; CloudWatch watches both and emails alarms](schematics/4-pickup-football.svg)

<sub>Diagram source: [`4-pickup-football.mmd`](schematics/4-pickup-football.mmd)</sub>

## What I did as the DevOps engineer

- **Built the platform.** One EC2 host per environment, ECR, S3, Parameter Store, the VPC module and CloudWatch, all in
  Terraform adapted from component 02. Every push plans; applying is a manual run in a GitHub Environment with its own
  OIDC role, and production applies only from `main`.
- **Built the delivery pipeline.** Every push to `dev` is linted, tested, scanned (hadolint, gitleaks, Trivy) and deployed
  over OIDC and SSM, with no SSH and no stored cloud keys, and ends in an HTTPS smoke test.
- **Brought production up (2026-12-10).** Applied it from `main`, fixed the two deploys after the first one, which stopped at the pre-deploy
  backup (written up in the [postmortem](evidence/postmortem-2026-12-10-production-bring-up.md)), copied the closed test's accounts from dev and compared 13 of 13 table counts before taking a verified backup.
  The new alarms fired as designed while it came up, with nobody on it yet: `app-down` for 25 minutes (20:20 to 20:45
  UTC), `cpu-credits-low` for 55 minutes (a new server starts with no CPU credits and had not earned 10 yet) and `backup-missing` for 3 hours,
  until verified backups started arriving in S3.
- **Made it observable.** Two written SLOs, an uptime probe, request counts reported every minute and CloudWatch alarms (20 across dev and production, all OK when I read AWS on
  2026-12-14, 2026-12-20 and 2026-12-21, twelve of them error-budget burn alarms). Alarm emails go to several addresses.
- **Made data loss detectable.** Each nightly backup is restored into a scratch database and checked against a SHA-256 and
  exact row counts before it is uploaded: on 2026-12-20, all 26 nightly backups still in S3 were verified on dev (2026-11-19 to 2026-12-14, when it was paused; backups are kept 30 days) and
  10 of 10 on production (2026-12-11 to 2026-12-20).
- **Tested failure on the real server.** On 2026-11-30 I stopped the API on purpose: the alarm fired after 8 min 6 s and the
  site was back about 5 s after the restart. A read-only load test sent about 113,000 requests with 0 errors.
- **Made dev pause itself when idle (applied 2026-12-14, first pause observed the same day).** After 120 minutes without app requests the dev
  server takes a backup and stops; the disk, data and address are kept. A small Lambda behind a private start link starts it
  again in about 2 to 3 minutes, a push to `dev` starts a paused server before deploying, and the deploy role gained only
  `ec2:StartInstances` on that one instance. Dev has no uptime check or backup-missing alarm in this mode, because they
  would fire every night; production keeps them. I read AWS on 2026-12-14: the wake Lambda and its start-link parameter exist, dev's uptime check and
  backup-missing alarm are gone, and production still has its own. The first pause came the same morning: the last app
  requests were at about 06:35 UTC, the server took a backup at 08:45:03 UTC (a 725,847-byte dump whose manifest says
  `checks=passed`, with the table row counts) and the instance was `stopped` when I read AWS at 08:52, about 2 hours 10
  minutes after the last request. One wake-up was timed later that day, by a deploy that found the server stopped: `/health`
  answered 200 about 31 s after the pipeline step that starts it (the private link itself was not timed).
- **Kept it cheap and safe.** The first 33 days cost $17.30 of usage, about $0.52 a day, all covered by AWS credits; with production added,
  the last three days ran about $0.98 a day. A budget and cost anomaly monitor email
  me before spend drifts; Trivy, gitleaks and Checkov gates; a pen test on 2026-12-08 found and fixed a race, then blocked 119 of 119 attacks (on a development
  PC, not AWS).

## Measured on AWS

CloudWatch, Route 53, Cost Explorer and S3, in UTC days. In the first measured week, 2026-12-07 to 2026-12-13, dev ran
all week; production has run since 2026-12-10 20:19 UTC, so it has 4 of the 7 days. The closed test moved from dev to
production on 2026-12-11.

<!-- scorecard:summary -->
| AWS, 2026-12-13 to 2026-12-19 (read 2026-12-20) | |
|---|---|
| Requests | 1,109 (dev 379, production 730) |
| Server errors (5xx) | 0 |
| Under 250 ms | 98.4% (the target is 95%) |
| Host CPU, dev | 3.6% average, 27.7% peak |
| Host CPU, production | 3.4% average, 38.9% peak |
| Alarms in `OK` | 20 of 20 on 2026-12-20 |
| Nightly backups in S3, dev | 26 of 26 verified (2026-11-19 to 2026-12-14) |
| Nightly backups in S3, production | 10 of 10 verified (2026-12-11 to 2026-12-20) |
| AWS usage for the period | $5.18 (the last day can still grow) |
<!-- /scorecard:summary -->

This table and the usage table below show the newest week. They are generated from a [dated snapshot](../scripts/scorecard/README.md), and
CI fails when the pages and the snapshot disagree. Dev has no requests after 2026-12-14 because it was paused.

The detail below was read on 2026-12-14, for 2026-12-07 to 2026-12-13:

| Measure | Result |
|---|---|
| Uptime, dev (Route 53 HTTPS check on `/health`, 16 locations, and a 5-minute probe) | 99.98% of health-check samples healthy and 2,015 of 2,016 probes up; the one gap was on 2026-12-11. Dev's checks were removed on 2026-12-14 when it was set to pause itself, so this is the last week they cover |
| Uptime, production | The Route 53 check was 100% healthy every day from 2026-12-11 to 2026-12-14 (91.2% on launch day, 2026-12-10, while the first deploys failed). One of the 864 probes from 2026-12-11 to 2026-12-13 failed, on 2026-12-13 at 06:15 UTC, during deploys to production at 06:01 and 06:19; the alarm needs two in a row, so it did not fire. I have not proven the deploys were the cause |
| Host CPU (`t3.micro`) | Dev 3.5% average, 29.9% peak; production 3.4% average, 48.0% peak (both peaks on 2026-12-11) |
| CPU credits | Dev never fell below 287.7 (full is 288). Production's started at 0, as a new server's do, and only rose on launch day; the `cpu-credits-low` alarm fired until it passed 10, 55 minutes later (corrected 2026-12-20: this page used to say they ran out). It had a daily minimum of 29.5 on 2026-12-11 and 214.4 on 2026-12-12, and stayed at or above 287.9 on 2026-12-13 |
| Instance and system status checks | 0 failures on both servers |
| Requests (the API's own counts in CloudWatch) | 4,584 requests (dev 2,643, production 1,941), 0 server errors (5xx), 115 slower than 250 ms: 97.5% under 250 ms against a 95% target (dev 97.7%, production 97.2%) |
| CloudWatch alarms | 20 alarms, all OK on 2026-12-14: 9 on dev (host checks, CPU credits and the six error-budget burn alarms) and 11 on production (those plus `app-down` and `backup-missing`). The only state changes since 2026-12-07 were production's three bring-up alarms above; no burn-rate alarm changed state. Dev's `app-down` and `backup-missing` alarms were removed on 2026-12-14 with its uptime checks |
| Nightly backups | All 32 nights still in S3 on dev (2026-11-13 to 2026-12-14; backups expire after 30 days) and 4 of 4 on production (2026-12-11 to 2026-12-14), none missing. Every backup manifest from 2026-12-06 to 2026-12-14 reads `checks=passed`: 51 on dev (which also backs up before each deploy and before pausing) and 28 on production |
| Cost | $17.30 of usage from 2026-11-11 to 2026-12-13, about $0.52 a day, all covered by AWS credits; $0 paid against the budget ($20 then, $35 since 2026-12-13). The 7 days cost $5.04: EC2 compute $2.58, VPC (which carries the public IPv4 addresses) $1.22, EBS and other EC2 $0.53, CloudWatch $0.33, Route 53 $0.30, Cost Explorer queries $0.09. The last three days, with both servers, ran about $0.98 each, so about $29 a month at that rate with dev always on, which dev's new pausing has since lowered (see [the cost decision](#the-cost-decision)) |
| Delivery pipeline (private repository, since 2026-12-07) | 72 push pipelines on `dev` and `main`: 41 deploys to dev and 22 to production succeeded, and the second and third production deploys failed (2026-12-10; the first and the fourth passed). 7 pipeline runs failed in total: the Trivy gate on fixable HIGH vulnerabilities (2 CI runs, 2026-12-07, fixed by upgrading the image's Alpine packages), the deploy over SSM on production (2 CI runs, 2026-12-10, the two deploys above) and a mobile typecheck on the ad banner commit (2 CI runs, 2026-12-11, a test mock's signature, fixed in the next commit). The seventh was the IaC scan step of the Infrastructure workflow on 2026-12-07; I have not written up its cause |

Usage per day in the newest week, counted from the API's own request metric (dev's figures include its demo traffic):

<!-- scorecard:usage -->
| Day (UTC) | Dev requests | Production requests | Slower than 250 ms |
|---|---|---|---|
| 2026-12-13 | 40 | 108 | 3 |
| 2026-12-14 | 339 | 49 | 12 |
| 2026-12-15 | no data | 350 | 2 |
| 2026-12-16 | no data | 178 | 1 |
| 2026-12-17 | no data | 5 | 0 |
| 2026-12-18 | no data | 33 | 0 |
| 2026-12-19 | no data | 7 | 0 |
<!-- /scorecard:usage -->

The daily counts for 2026-12-07 to 2026-12-13, and what they can and cannot say about the two SLOs, are in the
[SLO report](../projects/07-sre-reliability-lab/reports/futin-slo-2026-12-07_13.md).

Production's database, counted in the verified backup taken at 2026-12-14 03:15 UTC (demo mode is refused there, so these
are real accounts): 20 accounts, 8 groups, 9 matches, 18 sign-ups and 8 guest places, and no ratings yet. It started
with the 9 accounts and 7 matches copied from dev on 2026-12-11, had 18 accounts a day later and 20 from the evening of
2026-12-12. Dev's database (21 accounts, 7 groups, 10 matches, 83 ratings at its last backup) is not usage: it holds the
showroom's demo players and demo data.

## The drill on 2026-11-30

Run on the real development server and written up in the private repository's game-day report. Commands ran through
Systems Manager Run Command.

![Requests per minute during the load test, then the failed probes, the app-down alarm and the recovery during the outage drill](evidence/drill-2026-11-30.png)

<sub>Drawn from the CloudWatch data points and the alarm's state history by [`drill_chart.py`](evidence/drill_chart.py); it is a chart, not a console screenshot. The load test ran first (21:14 to 21:16 UTC), then the outage.</sub>

**Outage.** I stopped the API on purpose. The probe runs every 5 minutes and the alarm needs two failures in a row, so the
design is a page within 5 to 10 minutes. It held:

| Time (UTC) | Event |
|---|---|
| 21:17:41 | `docker compose stop api`; public `/health` answers 502 straight away |
| 21:25:47 | `app-down` goes to `ALARM` and publishes to the alerts topic (8 min 6 s after the stop) |
| 21:26:59 | `docker compose start api` |
| 21:27:04 | `/health` answers 200 again (about 5 s) |
| 21:30:47 | `app-down` back to `OK` at the next probe |

Total user-visible outage: 9 min 23 s. No data lost, because PostgreSQL kept running. Almost all of that time is waiting for
the second probe: a faster page would mean a probe every minute or an alarm on one failure, at the price of more false pages.
Since about 20:12 UTC on 2026-12-21, production's probe runs every minute, tries again 5 s after a failed check, and
`app-down` fires on one failed run (both tries failed). The new detection time is not measured yet.

**Load.** A 90-second read-only test of two public routes, through Caddy, sent about 113,000 requests at up to 1,365 a
second with 0 errors and a p99 of 25 ms at 12 clients. CloudWatch counted the same traffic, and CPU peaked at about 75%
while using about 7 of the 288 CPU credits.

**What this does not prove.** The load generator ran on the same 2-vCPU server, so it competed with the API for CPU. Both
routes are cheap reads: sign-in (slow password hashing), writes and database-heavy pages were not tested. The burn-rate
alarms are deployed and evaluating but have not fired, because real traffic never reached their thresholds. The first load
attempt was discarded because it never connected (the script did not send the TLS hostname Caddy needs).

## The dev server lost four times on 2026-12-21

FutIn's own game days, on its dev server: each run terminated the server, rebuilt it with Terraform and brought the service
and its data back. Two recovery paths, each tried before and after a round of fixes: FutIn's scripts (three manual steps,
including a re-run of the whole CI pipeline) and its Ansible runbook (two manual steps, run on the server through SSM).
[The full write-up](../projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md) has every figure and caveat.

| Minutes after the server was terminated | Scripts | Ansible runbook |
|---|---|---|
| Before the fixes: correct data back and checked | 15:32 | 36:34, after 2 manual restores |
| After the fixes: correct data back and checked | 12:52 | 7:50, no manual fix |

Before the fixes, the runbook's restore skipped itself on seeded demo data and still reported success, and the server ran
at a CPU throttled to 10% because it had no credits. The fixes: a restore guard that counts real users, a verify step that
compares row counts with the backup, per-task timings, and unlimited CPU credits on dev. Most of the gap after the fixes is
the scripts re-running CI (6:29) against the runbook deploying the image already built (41 s), not Ansible itself.

**What this does not prove.** One run each, on dev only, with a small database. Detection, with a probe added to dev for the drills that checked every minute, missed its 2-minute target in
every run (2:16 at best); production then probed every 5 minutes and needed 2 failures, about 10 minutes by design (faster since 2026-12-21, not measured). Health
answered before the data was back. A real failure would restore the nightly backup,
up to 24 hours old.

As read on 2026-12-21, dev is running in unlimited CPU credit mode, and it still pauses itself when idle. Its outage probe
was switched off after the drills, so dev has no outage alarm now. Production keeps its `app-down` and `backup-missing` alarms
(20 alarms in all, all OK).

## Measured by hand on 2026-12-14

| Measure | Result |
|---|---|
| Restore drill on production | The newest backup, downloaded from S3 into a scratch database: checksum matched, data checks clean, exact row counts matched for 19 tables; restore 2 s, whole drill 12 s. Live data was not touched and the three health checks made during it answered 200 |
| Errors during a deploy (dev) | One deploy, probed from outside: about 7 s of 502 while the containers were replaced. One server means a deploy is not zero-downtime |
| Waking the paused dev server (dev) | 200 about 31 s after the pipeline started it, one run |

## The next environment, rehearsed and switched off

The step after one server is written for FutIn in Terraform and kept switched off on dev: while off it is an ECS cluster,
task definitions, roles, security groups and a target group, none of them billed. Switching it on adds an Application
Load Balancer, PostgreSQL on RDS, an autoscaling Fargate service and a task that loads the newest verified backup into
RDS and compares every table's row count.

**Rehearsed once on dev (2026-12-14), then switched off:**

| Step | Result |
|---|---|
| Switching on | About 12 minutes, most of it RDS |
| Loading the newest backup into RDS | Checksum matched and all 19 tables matched the manifest's row counts; 71 s |
| The app behind the load balancer | `/health` (which queries the database) answered 200, a protected route 401, no errors in the logs |
| What it caught | `/metrics` was public: the single server's proxy blocks it and the load balancer did not. Fixed with a listener rule and checked |
| Switching off | About 6 minutes; no load balancer, database or task left |

Not covered: it ran over plain HTTP with demo settings, sign-in and the web screens were not tried, autoscaling and a
failed task were not exercised, production has no copy of it, and the pipeline does not deploy to it.

## What CI and the first real deploy caught, rather than me

- A production check rejected 23.7% of valid random JWT secrets, so about one deploy in four would not have started.
  It passed on my machine only because my secret happened to qualify. The fix was a looser rule and a test over
  thousands of random secrets.
- The image scan found 10 fixable HIGH vulnerabilities, all inside the `npm` bundled with Node. The fix was removing
  the package managers from the final image, not suppressing the finding.
- The first `terraform apply` failed on two things a `validate` never sees: a `for_each` whose keys depended on the
  Elastic IP and so were unknown until apply, and an apostrophe AWS rejects in a security-group rule description.
- The first deploy was refused by the AWS role: GitHub sends the repository's numeric id in the OIDC subject, so the
  trust policy written from the repository name did not match. The role now trusts that immutable form, which a
  renamed or re-created repository cannot reuse.
- The backup drill compared a restored backup with the live database, which changes whenever anyone uses the app, so a
  backup that restored but held wrong data would have passed. It now compares against exact counts recorded when the
  backup was taken.
- The first infrastructure apply through the pipeline was held at its plan: it would have replaced the alarm email
  subscription and the budget alerts, because the address stored as a GitHub secret did not match the real one. Nothing
  was applied until the plan showed only the intended change.
- AWS refused the uptime probe on the first apply: a new account allows only 10 concurrent Lambda runs and will not
  reserve any of them. The probe now runs without a reservation, with the reason written next to the setting.
- After a deploy, `/metrics` was briefly reachable from the internet: the deploy unpacked a new Caddy config, but the
  running container kept the old file. A post-deploy step now restarts Caddy when its config changes and fails the
  deploy if `/metrics` answers from outside, and the smoke test checks the same from GitHub.
- The production plan job failed on the state lock because a GitHub Actions expression (`a && b || c`) falls through to
  `c` when `b` is an empty string, so the production plan fell back to the development role. The expression now names each
  environment explicitly.
- When `main` first received the whole history, gitleaks flagged a made-up string in a test (a sample secret used to
  check that production accepts strong secrets). I added an ignore entry for that one finding, with the reason written
  next to it, instead of switching the scan off.
- A security audit on 2026-12-08 found a race the tests had missed: two group handovers sent at the same moment
  left a group with two owners in 29 of 30 runs. The handover now checks the owner again inside the locked transaction
  (1 owner in 30 of 30 runs), and a test sends two at once.

- The second and third deploys to production stopped at the backup that runs before every deploy (the first had passed; the
  [postmortem](evidence/postmortem-2026-12-10-production-bring-up.md) has the timeline). The script loaded the
  server's settings file as shell code, and the sender address `FutIn <no-reply@futin.app>` (spaces, `<` and `>`) is a
  syntax error there. The fix reads the file as plain text, and the CI stack drill now uses a sender like production's,
  so the next one fails in CI and not in a deploy. The nightly backup and the metrics report load the file the same
  way, so they had the same problem.
- The second failure showed that the pre-deploy backup ran the old scripts already on the server, because the fixed ones
  arrive with the deploy that runs after it. The deploy now unpacks the release's own backup scripts first.

- The first push of the next environment left 18 open Checkov findings, in a pipeline where the scan only reports.
  Reading the count caught it: two were fixed (database log export, tags copied to snapshots) and the rest got a written
  reason, back to 0 open.

- The first count check after copying the closed test into production printed one table and then "ALL COUNTS MATCH".
  A command inside the `while read` loop had consumed the rest of the counts file from standard input. The one-line
  output gave it away; the check was rewritten to read the file on its own descriptor and then compared 13 of 13 tables.

- Version 5 of the Android app closed on launch on a real phone (2026-12-11), with no message on screen. A cable and `adb logcat`
  showed a crash before any app code ran: Android's WorkManager could not create its database at startup. Comparing the
  version 4 and version 5 bundles showed WorkManager arrived with the new ads library, and the SDK 58 template turns R8
  shrinking on for release builds, which is why the crash trace had scrambled class names. I turned R8 shrinking off for
  Android release builds (one build property, confirmed in the generated Gradle file) and version 6 opened on the same
  phone. I did not isolate which R8 rule was at fault, so shrinking stays off instead of being patched with keep rules.

## Not yet proven

- **Request-level numbers at real scale.** The two environments together served 4,584 requests in the week to 2026-12-13
  and 1,109 in the week to 2026-12-19, with 0 server errors, which is too little to judge the SLOs or the burn-rate alarms.
- **A real outage.** The `app-down` alarm exists since 2026-11-28. It fired in the drill above and on production's own bring-up
  on 2026-12-10 (before anyone used it), never for an outage that affected users. It is
  built on an in-region probe because the Route 53 health check's alarm would have to live in us-east-1, which my
  organization's region policy blocks.
- **Burn-rate alarms firing.** The twelve alarms (six per environment) are deployed and report `OK` with real traffic behind them, but no error ratio
  has reached their thresholds.
- **Sign-in and write load on the real server.** Only a read load test ran there. The database drills (damaged backups,
  broken live data) ran on a development PC. Losing the whole dev server did run on AWS, four times on 2026-12-21
  ([the drills](../projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)), but never in production.
- **Production under real users.** Production has deployed from `main` since 2026-12-10 and holds the closed test's
  data, copied from `dev` that day (9 accounts, 5 groups, 7 matches; the count of every table was compared, then a
  verified backup). The app is not publicly released: production's web shows the home page, the legal pages and
  "open in FutIn" links, with the web app unlisted, and the Google Play closed-test build points at it. Its usage is small
  and measured above (1,941 requests in 4 days, 20 accounts, 18 sign-ups); I have not measured it under a larger group.
- **The next environment under load.** It was rehearsed once on dev with demo settings; HTTPS, sign-in, autoscaling,
  recovery from a failed task and a production copy are untested.
- **Dev pausing itself, beyond one pause.** It is applied, paused and was woken once on 2026-12-14 (see above); the wake-up
  from the private link has not been timed, and dev stayed stopped from 2026-12-14 to 2026-12-20, so it has not shown how it behaves when used daily. The
  measured figures on this page were taken before it, with dev always on.
- **The app on iPhone, and on more than one Android phone.** Version 6 opens and runs on one real Android phone and is in Google Play's closed test.
  Sign in with Google works with the real provider on the web in production (2026-12-12) but has not been tried on a
  phone; Sign in with Apple is tested only against locally signed test tokens, and the paid
  plans have not taken a real store purchase. No real ad has been served either: the AdMob account is approved, but the two apps wait for a public store listing.

## What CI and the pipeline have proven

- **CI**, green on `dev` on 2026-12-14 (commit 21b7c79, the latest I read): API lint, typecheck and
  361 tests; mobile typecheck, lint and 229 tests; hadolint; gitleaks; the Trivy image gate; a production-stack smoke
  test; a database-encryption check; and backup drills that refuse a damaged backup and broken live data.
- **Infrastructure workflow**, green on 2026-12-14: `terraform fmt`, a wiring check, `validate` for the bootstrap, dev and
  prod environments, TFLint, and Checkov with 0 failed checks (594 passed, 87 skipped, each skip with a written reason).
  The most recent applies, on 2026-12-14 through the Actions pipeline, added the self-pausing setup to dev (13 to add: the start link's API, Lambda and token; 1 to change: the
  deploy role's policy; 10 to destroy: dev's uptime probe, its Route 53 health check and its `app-down` and `backup-missing`
  alarms) and then changed one resource (0 to add, 0 to destroy).
- **The deploy job** has run end to end: image build and SBOM, push to ECR, deploy over SSM through the OIDC role, and an
  HTTPS smoke test against the running server that checks `/health`, the request ID header and that `/metrics` is not public.
- **Running on AWS** since 2026-11-11: a restore drill that downloads the newest backup from S3 and checks it (15 tables,
  row counts matching the manifest); an alarm when no verified backup reaches S3 for 26 hours; a Route 53 HTTPS health
  check on `/health` from 16 locations (production's now; dev's was removed on 2026-12-14); CloudWatch alarms for host and OS failure and low CPU credits; alarm, budget and
  cost-anomaly emails. Added 2026-11-28: the uptime probe and its `app-down` alarm.

## How the platform is built

| Area | What it uses |
|---|---|
| CI (adapted from [01](../projects/01-secure-cicd-pipeline/README.md)) | Lint, typecheck, API and mobile tests (API against a real PostgreSQL), hadolint, gitleaks, Trivy gate on the image, SBOM, a production-stack smoke test. As in 01 and 02, every action is pinned to a commit SHA, checkouts keep no Git token on disk, and Checkov writes SARIF plus a summary of open versus documented skips |
| Infrastructure (adapted from [02](../projects/02-aws-terraform-platform/README.md)) | Terraform: the VPC module with NAT and flow logs made optional, one EC2 host (`t3.micro`), ECR, S3, Parameter Store, CloudWatch alarms; provider lock files committed |
| Infrastructure pipeline (from [02](../projects/02-aws-terraform-platform/README.md)) | Every push to `dev` and every pull request that touches `infra/` runs `terraform plan` with a read-only OIDC role and shows the changes in the run summary. Applying is a manual run in a GitHub Environment: it plans again and applies exactly that plan, with a separate role only that environment can assume, whose IAM rights are limited to this environment's own roles. Each environment is planned from the branch that deploys it (dev from `dev`, production from `main`, both on pull requests), and production applies only from `main`, in its own GitHub Environment with its own plan and apply roles. Settings reach Terraform only when set, so each environment keeps its defaults |
| Delivery | Deploy role trusts one branch of one repository, pinned to GitHub's immutable OIDC subject (repository ids, not just names); the image is pushed to ECR and started over SSM, no SSH, port 22 closed. The deploy job runs only after every other check passes and ends with an HTTPS smoke test |
| Observability and SLOs (from [04](../projects/04-observability-slo/README.md)) | A request ID on every response and in error bodies, Prometheus-format `/metrics` by route (answered with 404 from outside by Caddy), two written SLOs (99.5% availability, 95% of requests under 250 ms) with the PromQL to measure them and an error-budget policy. An uptime probe (a small Lambda in the server's region that calls `/health` every minute, since 2026-12-21, and tries again 5 s after a failure) feeds an `app-down` alarm that emails when one probe run fails both tries or the probe stops reporting. Since 2026-11-30, request counts reach CloudWatch every minute and four window alarms and two composite alarms watch the error ratio (fast burn at 7.2% over 1 hour and 5 minutes, slow burn at 3% over 6 hours and 30 minutes; a window with too few requests counts as healthy) |
| Data safety (from [08](../projects/08-disaster-recovery-autopilot/README.md)) | Database accepts encrypted connections only; each nightly backup is restored into a scratch database and checked when it is taken, and carries a SHA-256 and exact row counts; a backup of live data that fails its integrity checks is refused; `restore.sh` runs the drill before replacing anything |
| Reliability practice (from [07](../projects/07-sre-reliability-lab/README.md)) | Game days with hypotheses and measured results: crashes, a memory leak and spoofed addresses, then damaged backups and broken live data (both on a development PC), the outage and load drill on the AWS server (2026-11-30), and four rebuilds of a lost dev server on AWS (2026-12-21), with and without the Ansible runbook ([the drills](../projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)). Runbooks per alarm, written recovery targets and a postmortem template |
| Application security | Rotating refresh tokens with reuse detection, login lockout per email and address (so one attacker cannot lock the owner out) with a cap across addresses, a default rate limit on every API route, row locks so a roster never overfills. A security audit and pen test on 2026-12-08, against the production stack on a development PC (not AWS): four findings fixed (a race that could leave a group with two owners, the lockout, the missing default limit, vulnerable packages), two accepted with reasons; afterwards 119 of 119 attacks blocked (sign-in, access between groups, injection, uploads, races, exposure), 0 server errors |
| Release readiness | Production was applied on 2026-12-10 (about $14–15 a month): a second server like dev, demo mode refused, and a real domain (futin.app), sender, moderators and alert email required before it starts. The app is named FutIn (store id `com.futin.app`); the store checklist, listing texts and privacy answers are ready. A signed Android build is in Google Play's closed test with 12 testers (since 2026-12-11; Google requires 14 days), and the Apple account is still being verified. The app ships on the phone stores only: production's web shows a FutIn home page, the legal pages and "open in FutIn" links, while the dev server keeps the whole web app |

## The cost decision

One server at about $14 a month (including the uptime check) instead of ECS, a load balancer and a NAT gateway at
$40–50+ before there are users. Measured since the dev server started on 2026-11-11: $0.49 to $0.52 a day with one server (2026-12-07 to 2026-12-09),
which is about $15 a month, so the estimate held. Production, a second server like dev, brought the last three days to
about $0.98 a day. It is a deliberate first-deployment choice, scaled up once real users need the capacity:
the image, settings and backups carry over unchanged when traffic justifies moving to ECS and RDS, and the conditions for
that move were [written down in advance](capacity-and-cost.md#when-i-will-move-to-ecs-and-rds); the environment to move to is now built and switched off. A $35 monthly budget and a cost anomaly monitor, both in Terraform, email me before
spend drifts. Since 2026-12-14 dev is also set to stop when nobody uses it, which lowered the bill to about $0.69 a day
on 2026-12-15 to 2026-12-17, against about $0.98 on 2026-12-12 and 2026-12-13 with both servers on. Dev was stopped for all of those three days, so that is the most
pausing can save, not a typical week. The $35 budget is confirmed in AWS, and no money has been paid against it: credits covered all $17.30
of usage to 2026-12-13.

## The product behind it

These are the app's own features, listed for context. The operations work above is what I want to be hired for.

| Feature | How it works |
|---|---|
| Match guests | Admins fill free places with numbered guests. Guests count toward capacity under the same row locks as sign-ups, play on teams with a neutral strength, and their goals count in the score. They live in their own table, so they never enter ratings, stats or rankings, and nothing changes after kickoff |
| Paid plans | One optional personal plan, FutIn Plus (since 2026-12-06 it replaces the two earlier plans), is built into the API and app but not on sale. A RevenueCat webhook checks a shared secret in constant time, applies each event once by its id, and keeps a cancelled plan until it expires. Plus unlocks unlimited groups and live stats; no ads, card styles and fixed teams are listed in the app as coming soon, not as included. Tested with test events only. The phone app now has the store purchase flow through the RevenueCat SDK, but it stays off in store builds until the Play subscription and the RevenueCat keys exist, so no real purchase has happened |
| Ads | One small AdMob banner on Home and the group table, phone only: non-personalised requests, content rating capped at PG, and Google's consent form in the EU and UK. Store builds show nothing until real ad ids are set, and test builds show Google's test ad. The Android and iPhone AdMob apps, with a banner unit each, exist in an approved account but wait for a public store listing, so no real ad has been served. Plus is meant to remove the ads, which is not built yet |
| Fair teams | A pure function splits players by position, then spreads the strongest of each position so both teams end level on average strength. Strength comes from received ratings (this group first, then everywhere, recent matches weighted a little more) nudged by recent results. Measured over 400 simulated groups (not real matches yet): average gap between teams 0.19 points, against 1.27 without it. The randomizer is optional and admins can still change teams by hand |
| Sign-in with Google and Apple | The API checks the provider's signature, issuer, audience, expiry and nonce, and keeps only the provider's stable id. A provider login links to an existing account only when that account's email was confirmed, so registering someone's address first cannot take the account over. Accounts without a password confirm deletion with the provider |
| Showroom and language | Since 2026-12-13 the app starts in Spanish for everyone, with a switch to English. On a computer, `dev.futin.app` shows the brand beside a phone running the real app, with post and story sized views for screenshots. A player studio there creates and edits demo players, matches and ratings and can reset the demo; it exists only in demo mode and touches only demo accounts |
| Privacy by design | Profile photos are small, stored in the database (so backups cover them) and visible only to people who share a group. Share cards are drawn on the phone and show only the player's own numbers; the predicted win chance used for balancing is never shown or returned |

`TypeScript` `Fastify` `PostgreSQL` `Expo` `Docker Compose` `Caddy` `Terraform` `AWS` `GitHub Actions` `SLOs`

More on this: [decision records](decisions/README.md) and the [capacity and cost model](capacity-and-cost.md).

Back to the [portfolio README](../README.md).

---

Next: [1 · Delivery platform](1-delivery-platform.md) · [All pages](README.md)

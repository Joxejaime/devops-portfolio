# Fut In: a real product on AWS

*Part of the [portfolio](../README.md). The other three projects are listed in the [showcase index](README.md).*

Applied project 4: the portfolio's practices running a deployed product. This page holds the full evidence; the front
page keeps only the summary.


The same practices on a real product I co-founded: **Fut In** (formerly Juega App), a free iOS and Android app, with a web version that stays open until the store release, that organizes
pickup football matches: sign-ups, guest places for people without the app, teams balanced from past ratings and
results, teammate ratings, goals and own goals, and monthly and yearly stats that players can share as cards. Two
optional paid plans (Fut In Plus for players, Organizador for group organizers) are built into the API and app but not
on sale yet. Teams can be shown on a pitch in real formations. It is **live and running** on an AWS EC2
instance that I created and configured myself, with Terraform adapted from component 02, and every push to `dev`
is deployed to it by GitHub Actions. Test users are using it now (a closed test, not a public release).
`dev` is the branch and environment that is deployed today; `main` is the production branch, and CI runs on both.
I own development and operations; my partner owns marketing and sales. The source is in a private repository because
the app is headed to the App Store and Google Play; the architecture and the decisions are public here.
The app is renamed Fut In (store id `com.futin.app`), and a checklist for the store release is written. Production is
ready but deliberately switched off: it is written in Terraform and wired into the pipeline with its own roles, so
it costs nothing until the store release. The domain and the developer accounts come with that release.

![Fut In architecture: clients reach Caddy, the API and PostgreSQL on one EC2 host; GitHub Actions pushes to ECR through OIDC and deploys over SSM; nightly backups go to S3](schematics/4-pickup-football.svg)

<sub>Diagram source: [`4-pickup-football.mmd`](schematics/4-pickup-football.mmd)</sub>

| Area | What it uses |
|---|---|
| CI (adapted from [01](../projects/01-secure-cicd-pipeline)) | Lint, typecheck, API and mobile tests (API against a real PostgreSQL), hadolint, gitleaks, Trivy gate on the image, SBOM, a production-stack smoke test. As in 01 and 02, every action is pinned to a commit SHA, checkouts keep no Git token on disk, and Checkov writes SARIF plus a summary of open versus documented skips |
| Infrastructure (adapted from [02](../projects/02-aws-terraform-platform)) | Terraform: the VPC module with NAT and flow logs made optional, one EC2 host (`t3.micro`), ECR, S3, Parameter Store, CloudWatch alarms; provider lock files committed |
| Infrastructure pipeline (from [02](../projects/02-aws-terraform-platform)) | Every push to `dev` and every pull request that touches `infra/` runs `terraform plan` with a read-only OIDC role and shows the changes in the run summary. Applying is a manual run in a GitHub Environment: it plans again and applies exactly that plan, with a separate role only that environment can assume, whose IAM rights are limited to this environment's own roles. The first apply through it ran on 2026-11-28 and added the uptime probe. Each environment is planned from the branch that deploys it (dev from `dev`, production from `main`, both on pull requests), and production applies only from `main`, in its own GitHub Environment with its own plan and apply roles. Settings reach Terraform only when set, so each environment keeps its defaults |
| Delivery | Deploy role trusts one branch of one repository, pinned to GitHub's immutable OIDC subject (repository ids, not just names); the image is pushed to ECR and started over SSM, no SSH, port 22 closed. The deploy job runs only after every other check passes and ends with an HTTPS smoke test |
| Observability and SLOs (from [04](../projects/04-observability-slo)) | A request ID on every response and in error bodies, Prometheus-format `/metrics` by route (answered with 404 from outside by Caddy), two written SLOs (99.5% availability, 95% of requests under 250 ms) with the PromQL to measure them and an error-budget policy. An uptime probe (a small Lambda in the server's region that calls `/health` every 5 minutes) feeds an `app-down` alarm that emails when two probes in a row fail or the probe stops reporting |
| Data safety (from [08](../projects/08-disaster-recovery-autopilot)) | Database accepts encrypted connections only; each nightly backup is restored into a scratch database and checked when it is taken, and carries a SHA-256 and exact row counts; a backup of live data that fails its integrity checks is refused; `restore.sh` runs the drill before replacing anything |
| Reliability practice (from [07](../projects/07-sre-reliability-lab)) | Two game days with hypotheses and measured results: crashes, a memory leak and spoofed addresses, then damaged backups and broken live data. Runbooks per alarm, written recovery targets and a postmortem template |
| Application security | Rotating refresh tokens with reuse detection, per-account login lockout, row locks so a roster never overfills |
| Release readiness | Production is ready to apply but not created, so it adds no cost: a second server like dev, demo mode refused, and a real domain, sender, moderators and alert email required before it starts. The app ships on the phone stores only; a server setting turns the web into the legal pages plus "open in Fut In" links on release day, while the dev server keeps the whole web app |
| Match guests | Admins fill free places with numbered guests. Guests count toward capacity under the same row locks as sign-ups, play on teams with a neutral strength, and their goals count in the score. They live in their own table, so they never enter ratings, stats or rankings, and nothing changes after kickoff |
| Paid plans | A RevenueCat webhook that checks a shared secret in constant time, applies each event once by its id, and keeps a cancelled plan until it expires. A group counts as premium only while its owner or an admin holds Organizador. Tested with test events only; real store purchases are not wired yet |
| Fair teams | A pure function splits players by position, then spreads the strongest of each position so both teams end level on average strength. Strength comes from received ratings (this group first, then everywhere, recent matches weighted a little more) nudged by recent results. Measured over 400 simulated groups (not real matches yet): average gap between teams 0.19 points, against 1.27 without it. The randomizer is optional and admins can still change teams by hand |
| Sign-in with Google and Apple | The API checks the provider's signature, issuer, audience, expiry and nonce, and keeps only the provider's stable id. A provider login links to an existing account only when that account's email was confirmed, so registering someone's address first cannot take the account over. Accounts without a password confirm deletion with the provider |
| Privacy by design | Profile photos are small, stored in the database (so backups cover them) and visible only to people who share a group. Share cards are drawn on the phone and show only the player's own numbers; the predicted win chance used for balancing is never shown or returned |

*The cost decision: one server at about $14 a month (including the uptime check) instead of ECS, a load balancer
and a NAT gateway at $40–50+ before there are users. Measured since the server started on 2026-11-11: a steady $0.46 a
day, which is $14 a month, so the estimate held. It is a deliberate first-deployment choice, scaled up once real
users need the capacity: the image, settings and backups carry over unchanged when traffic justifies moving to ECS
and RDS, and the conditions for that move are written down in advance. A $20 monthly budget and a cost anomaly
monitor, both in Terraform, email me before spend drifts.*

`TypeScript` `Fastify` `PostgreSQL` `Expo` `Docker Compose` `Caddy` `Terraform` `AWS` `GitHub Actions` `SLOs`

**Proven** (CI green on `dev` on 2026-11-29; `main` last passed on 2026-11-24 and is behind `dev`): API
lint, typecheck and 330 tests, mobile typecheck, lint and 208 tests, hadolint, gitleaks, the Trivy image gate, a production-stack smoke test, a database-encryption check,
and backup drills that refuse a damaged backup and broken live data. The Terraform has been applied to my AWS
account, the instance is up and serving, and the deploy job has run end to end: image build and SBOM, push to ECR, deploy over SSM through the
OIDC role, and an HTTPS smoke test against the running server that checks `/health`, the request ID header and
that `/metrics` is not public. Infrastructure workflow: `terraform fmt`, wiring check, `validate` for the bootstrap,
dev and prod environments, TFLint pass, and Checkov with 0 open findings (52 skips, each with a written reason).
The most recent apply, on 2026-11-28 through the Actions pipeline, finished with 3 resources added and 1 destroyed; the next plan for dev showed no changes.
**Running on AWS** (set up and verified 2026-11-11, all still OK on 2026-11-23): a restore drill that downloads the newest backup from S3 and checks it
(15 tables, row counts matching the manifest); an alarm when no verified backup reaches S3 for 26 hours; a Route 53
HTTPS health check on `/health` from 16 locations; CloudWatch alarms for host and OS failure and low CPU credits;
and alarm, budget and cost-anomaly emails. Added 2026-11-28: the uptime probe and its `app-down` alarm. The alarm reported OK
once the first probes arrived, and the latest deploy (also 2026-11-28) came up healthy.
**Measured on AWS** (CloudWatch and Route 53, 7 days to 2026-11-28, with test users on the app):

| Measure | Result |
|---|---|
| Uptime (Route 53 HTTPS check on `/health`, 16 locations) | 100% healthy for all 7 days |
| Host CPU (`t3.micro`) | 1.9% average, 16.8% peak |
| CPU credits | Full at 288 the whole week, so the burstable host never ran short |
| Instance and system status checks | 0 failures |
| CloudWatch alarms | All 5 OK (app down, backup missing, CPU credits, instance check, system check) |
| Nightly backups | Verified and uploaded every night through 2026-11-28, 22 kept (each restored and checked before upload) |
| Cost | $8.10 of usage from 2026-11-11 to 2026-11-28 ($0.45 a day: EC2, its public IPv4 address, EBS, Route 53 and the probe), all covered by AWS credits; $0 paid against the $20 budget |
| Usage (closed test, database counts on 2026-11-28) | 21 accounts, 13 of them joined in the last 7 days; 10 groups; 18 matches, 6 in the last 7 days; 55 sign-ups and 13 guest places |
| API errors | 0 error-level log lines in the 7 days |

These are host, uptime and database numbers. Request counts, error rate and latency come from the API's `/metrics`, which is
kept off the internet and is not collected into CloudWatch yet, so they are not published here.

**Not yet proven:** request-level numbers from real users (requests, error rate and latency; see above), an alert for a real outage (the `app-down` alarm exists since 2026-11-28, built on an in-region probe because
the Route 53 health check's alarm would have to live in us-east-1, which my organization's region policy blocks; it has never fired for a real outage), the load
test and failure drills repeated on the real server (they ran on a development PC), burn-rate alerts, a deploy from
`main` (production is ready and wired into the pipeline but switched off until the store release, so the job stays skipped), and the app on
real iOS and Android devices. Sign in with Google and Apple is tested only against locally signed
test tokens, not the real providers, and the paid plans have not taken a real store purchase. Source code is available on request for hiring processes.

What CI and the first real deploy caught, rather than me:
- A production check rejected 23.7% of valid random JWT secrets, so about one deploy in four would not have started.
  It passed on my machine only because my secret happened to qualify. The fix was a looser rule and a test over
  thousands of random secrets.
- The image scan found 10 fixable HIGH vulnerabilities, all inside the `npm` bundled with Node. The fix was removing
  the package managers from the final image, not suppressing the finding.
- When `main` first received the whole history, gitleaks flagged a made-up string in a test (a sample secret used to
  check that production accepts strong secrets). I added an ignore entry for that one finding, with the reason written
  next to it, instead of switching the scan off.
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

Back to the [portfolio README](../README.md).

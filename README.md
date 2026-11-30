# DevOps & Cloud portfolio — Jaime Castillo Araujo

**Three projects covering the path from a commit to a deployed service, staying up under failure, and
recovering with evidence.** Built as eight self-contained components, each with its own tests, docs, diagrams and
CI pipeline. All eight run on GitHub Actions and the latest run of each passes; the one failure in their history is
listed below. A real product, [Fut In](#4--applied-fut-in-private-product-deployed), runs live on AWS using
several of them.

`Terraform` `Kubernetes` `AWS` `GitHub Actions` `Docker` `Prometheus` `Argo CD` `Python`

---

## About me

I'm **Jaime Castillo Araujo**, based in Managua, Nicaragua.

I'm a DevOps and cloud engineer. I've worked as a **freelance DevOps and cloud consultant (part-time) since 2023**, and
I'm **co-founder and technical lead of Fut In** (section 4), which I built and run on AWS. I came from a tech
support background.

That background is where this portfolio comes from. Time on the receiving end of outages teaches you which alerts
are worth waking someone for, why a runbook matters more than a dashboard, and how much of an incident is
communication rather than terminal commands. These projects are the next step: building the delivery pipelines,
the infrastructure and the recovery tooling that decide whether a support queue is calm or on fire.

### What I'm looking for

Open to **remote roles across Latin America**, not limited to Nicaragua.

- DevOps Engineer
- Cloud Engineer / AWS Engineer
- Platform or Infrastructure Engineer
- SRE, where the role is about reliability engineering rather than the pager alone

This repository is deliberately explicit about what has actually been run versus what has only been written. I'd
rather be hired on what I can defend.

### How this was built

I build this with Claude Code, Anthropic's AI coding tool, under strong human oversight. Claude is the working
tool; the decisions, the review and the control are mine. I decide what gets built and what each component has to
prove, review the changes, check the repositories, decide what to fix or move, and run and debug the results. I keep
a human hand on security and control throughout. The results in the tables below come from checks that actually
ran, in GitHub Actions or locally. Anything not yet run is listed under "Not proven anywhere yet".

### Contact

| | |
|---|---|
| Email | [castilloajosejaime@gmail.com](mailto:castilloajosejaime@gmail.com) |
| GitHub | [@Joxejaime](https://github.com/Joxejaime) |
| LinkedIn | [jaime-castillo-araujo](https://www.linkedin.com/in/jaime-castillo-araujo) |
| Location | Managua, Nicaragua · open to remote across LatAm |

---

## 1 · [Delivery platform](showcase/1-delivery-platform.md)

[![From a commit to an on-call page](showcase/schematics/1-delivery-platform.svg)](showcase/1-delivery-platform.md)

One service followed from a commit to an on-call page. A pipeline that refuses to ship a vulnerable image,
a multi-AZ AWS platform designed to deploy without stored cloud keys, GitOps promotion by pull request, and error-budget
SLO alerting with runbooks. Its Terraform and keyless OIDC deploy are applied on a real AWS account and running in
Fut In (section 4), on one host rather than the multi-AZ layout.

*The Trivy gate failed its first real run on four fixable HIGH CVEs in the base image — the fix was removing
the package installers and flattening the runtime so the scanned image is exactly the image that runs.*

`GitHub Actions` `Docker` `Trivy` `cosign` `Terraform` `ECS Fargate` `IAM OIDC` `Kustomize` `Argo CD` `Prometheus`
→ components [01](projects/01-secure-cicd-pipeline) · [02](projects/02-aws-terraform-platform) · [03](projects/03-k8s-gitops) · [04](projects/04-observability-slo)

## 2 · [Reliability and recovery](showcase/2-reliability-and-recovery.md)

[![What happens when it breaks: stay up, prove it, recover](showcase/schematics/2-reliability-and-recovery.svg)](showcase/2-reliability-and-recovery.md)

Three answers to the same question: what happens when it breaks? A gateway that keeps serving through a
provider outage, a lab that states reliability as numbers and rehearses failure against them, and an autopilot
that drives recovery and drafts the postmortem from the timeline it observed.

*In a simulated total outage of the primary provider, all 180 requests still succeeded through the fallback.
A 5% error rate pages after 18 minutes, having spent 2.2% of the monthly error budget — and that delay is
defensible, not accidental.*

`Python` `Prometheus` `Alertmanager` `PostgreSQL` `chaos experiments` `circuit breakers` `SLOs`
→ components [05](projects/05-ai-reliability-platform) · [07](projects/07-sre-reliability-lab) · [08](projects/08-disaster-recovery-autopilot)

## 3 · [Developer platform](showcase/3-developer-platform.md)

[![Make the secure path the easy path](showcase/schematics/3-developer-platform.svg)](showcase/3-developer-platform.md)

A paved road: one command produces a production-shaped service that already satisfies every guardrail, and the
same rules audit any existing repository by rule ID.

*Every policy rule carries a mutation test that breaks one thing and expects the checker to name that rule.*

`Python` `Jinja2` `Terraform` `Kubernetes` `policy-as-code` `OIDC`
→ component [06](projects/06-self-service-platform)

---

## 4 · Applied: Fut In (private product, deployed)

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

![Fut In architecture: clients reach Caddy, the API and PostgreSQL on one EC2 host; GitHub Actions pushes to ECR through OIDC and deploys over SSM; nightly backups go to S3](showcase/schematics/4-pickup-football.svg)

<sub>Diagram source: [`4-pickup-football.mmd`](showcase/schematics/4-pickup-football.mmd)</sub>

| Area | What it uses |
|---|---|
| CI (adapted from [01](projects/01-secure-cicd-pipeline)) | Lint, typecheck, API and mobile tests (API against a real PostgreSQL), hadolint, gitleaks, Trivy gate on the image, SBOM, a production-stack smoke test. As in 01 and 02, every action is pinned to a commit SHA, checkouts keep no Git token on disk, and Checkov writes SARIF plus a summary of open versus documented skips |
| Infrastructure (adapted from [02](projects/02-aws-terraform-platform)) | Terraform: the VPC module with NAT and flow logs made optional, one EC2 host (`t3.micro`), ECR, S3, Parameter Store, CloudWatch alarms; provider lock files committed |
| Infrastructure pipeline (from [02](projects/02-aws-terraform-platform)) | Every push to `dev` and every pull request that touches `infra/` runs `terraform plan` with a read-only OIDC role and shows the changes in the run summary. Applying is a manual run in a GitHub Environment: it plans again and applies exactly that plan, with a separate role only that environment can assume, whose IAM rights are limited to this environment's own roles. The first apply through it ran on 2026-11-28 and added the uptime probe. Each environment is planned from the branch that deploys it (dev from `dev`, production from `main`, both on pull requests), and production applies only from `main`, in its own GitHub Environment with its own plan and apply roles. Settings reach Terraform only when set, so each environment keeps its defaults |
| Delivery | Deploy role trusts one branch of one repository, pinned to GitHub's immutable OIDC subject (repository ids, not just names); the image is pushed to ECR and started over SSM, no SSH, port 22 closed. The deploy job runs only after every other check passes and ends with an HTTPS smoke test |
| Observability and SLOs (from [04](projects/04-observability-slo)) | A request ID on every response and in error bodies, Prometheus-format `/metrics` by route (answered with 404 from outside by Caddy), two written SLOs (99.5% availability, 95% of requests under 250 ms) with the PromQL to measure them and an error-budget policy. An uptime probe (a small Lambda in the server's region that calls `/health` every 5 minutes) feeds an `app-down` alarm that emails when two probes in a row fail or the probe stops reporting |
| Data safety (from [08](projects/08-disaster-recovery-autopilot)) | Database accepts encrypted connections only; each nightly backup is restored into a scratch database and checked when it is taken, and carries a SHA-256 and exact row counts; a backup of live data that fails its integrity checks is refused; `restore.sh` runs the drill before replacing anything |
| Reliability practice (from [07](projects/07-sre-reliability-lab)) | Two game days with hypotheses and measured results: crashes, a memory leak and spoofed addresses, then damaged backups and broken live data. Runbooks per alarm, written recovery targets and a postmortem template |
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

These are host, uptime and database numbers. Since 2026-11-30 the API's request counts (requests, 5xx responses and responses
slower than 250 ms) are also sent to CloudWatch every minute, and six burn-rate alarms watch them; the endpoint itself stays
off the internet. The only traffic recorded so far is my own tests (below), so no request-level numbers from real users
are published yet.

**Run on the AWS server on 2026-11-30** (written up in the private repository's game-day report):
the `app-down` alarm fired 8 min 6 s after I stopped the API on purpose and the site was back about 5 s after I started it
(9 min 23 s outage in all, no data lost); a 90-second read-only load test of two public routes sent about 113,000 requests
at up to 1,365 a second with 0 errors, p99 25 ms, and used about 7 of the 288 CPU credits. The load generator ran on the same
server and the routes are cheap reads, so sign-in and writes are still unmeasured.

**Not yet proven:** request-level numbers from real users (requests, error rate and latency; see above), an alert for a real outage (the `app-down` alarm exists since 2026-11-28, built on an in-region probe because
the Route 53 health check's alarm would have to live in us-east-1, which my organization's region policy blocks; it fired in the drill above, never for a real outage), burn-rate
alerts firing (the six alarms are deployed and evaluating, but no error ratio has reached their thresholds), sign-in and write load and
the database and server-loss drills on the real server (the API-stop drill and a read load test ran there; the rest ran on a development PC), a deploy from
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

---

## What is proven, and what is not

Nothing here is claimed unless it has been run. Each component README ends with its own
**Verification status** table.

| Component | Checks that have run | Where |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline) Secure CI/CD | Lint, 15 unit tests, hadolint, gitleaks, image build, container smoke test, Trivy gate, SBOM, GHCR publish by digest, cosign keyless signature, provenance attestation | GitHub Actions |
| [02](projects/02-aws-terraform-platform) AWS platform | `fmt`, module wiring check, `init` + `validate` for bootstrap/dev/prod, 7 `terraform test` runs on the network module (mocked provider), TFLint, Checkov (21 findings triaged) | GitHub Actions |
| [03](projects/03-k8s-gitops) Kubernetes GitOps | `kustomize build`, strict kubeconform validation, policy checks on both overlays, 15 policy tests | GitHub Actions |
| [04](projects/04-observability-slo) Observability | Drift check, promtool config and rule checks, 8 alert-rule scenarios, amtool, compose validation; one real end-to-end alert run | GitHub Actions, local |
| [05](projects/05-ai-reliability-platform) AI reliability | 46 unit and end-to-end tests, image build and scan, Terraform checks; provider-outage drill | GitHub Actions, local |
| [06](projects/06-self-service-platform) Developer platform | 32 tests, scaffold → validate → generated-tests round trip, Terraform checks | GitHub Actions |
| [07](projects/07-sre-reliability-lab) SRE lab | Lint, SLO validation, 34 tests including live chaos experiments, promtool rule checks | GitHub Actions |
| [08](projects/08-disaster-recovery-autopilot) DR autopilot | Lint, playbook validation, 92 pytest tests (91 pass and 1 is skipped on GitHub's runners, which cannot bind IPv6 loopback) against a real PostgreSQL 16 server, three recovery drills with their postmortem drafts committed | GitHub Actions, local |

### Running live in Fut In

[Fut In](#4--applied-fut-in-private-product-deployed) is a deployed product that reuses these components.
These pieces run today on the instance I created and configured, and the checks behind them pass in that product's
CI and deploy. That is evidence for the practices, not for the eight folders above, which are unchanged: Fut In's
versions are adapted copies in a private repository, and its deployed environment is `dev`.

| Component | Used in Fut In | Not used there |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline) Secure CI/CD | Same gate structure: hadolint, gitleaks, Trivy at HIGH/CRITICAL, SBOM, and a deploy job that waits for every other check. The "remove the package managers from the image" fix was reused after Trivy found 10 HIGH findings inside the bundled `npm` | cosign signing, provenance, publishing by digest |
| [02](projects/02-aws-terraform-platform) AWS platform | The VPC module (with NAT and flow logs made optional), the state bucket and OIDC provider bootstrap, the OIDC deploy role with no stored keys, TFLint and Checkov. **Applied to a real AWS account** and deployed through; since 2026-11-28 infrastructure changes also go through a plan-on-every-push, manual-apply workflow in a GitHub Environment | The ECS service module, multi-AZ layout, production environment |
| [03](projects/03-k8s-gitops) Kubernetes GitOps | Nothing | Everything: Fut In runs on one host with Docker Compose |
| [04](projects/04-observability-slo) Observability | The SLO method: two written objectives, error-budget policy, request metrics by route, with the PromQL to measure them, plus an uptime probe and an `app-down` alarm that emails when the site stops answering | The Prometheus, Alertmanager and Grafana stack runs in CI (a real fault fires the burn-rate alert and it reaches the pager route), but not against Fut In, whose request metrics are not collected yet, so nothing alerts on burn rate there |
| [05](projects/05-ai-reliability-platform) AI reliability | Nothing yet: its ECS Fargate, ALB and autoscaling Terraform is planned for Fut In once it reaches 5,000 users | Everything today |
| [06](projects/06-self-service-platform) Developer platform | Nothing yet: its per-service environment module is planned for Fut In once it reaches 5,000 users | Everything today |
| [07](projects/07-sre-reliability-lab) SRE lab | The game-day method (hypothesis, injection, observation, verdict, follow-ups). Two game days run: crashes, memory runaway, spoofed addresses, load, then damaged backups and broken live data. One finding is live: a CloudWatch low-CPU-credits alarm on the instance | The chaos runner and simulator code; both game days ran on a development PC, not on AWS |
| [08](projects/08-disaster-recovery-autopilot) DR autopilot | The ideas, adjusted into shell scripts and **deployed on the instance** (a verified backup with a manifest every night at 03:15 UTC from 2026-11-12, 18 of 18 through 2026-11-29): restore every backup into a scratch database, verify checksum and row counts, refuse suspect data, a restore drill before any real restore; CI proves the refusals on every push. A drill from the S3 copy has passed on the server, and an alarm fires if no verified backup reaches S3 for 26 hours. Also runbooks per alarm, RPO/RTO, a postmortem template | The `drpilot` service as written (its logic runs as the shell scripts instead); no real incident has happened, so no postmortem has been written from one |

Live status of all eight pipelines:

[![01](https://github.com/Joxejaime/devops-portfolio/actions/workflows/01-secure-cicd.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/01-secure-cicd.yml)
[![02](https://github.com/Joxejaime/devops-portfolio/actions/workflows/02-terraform.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/02-terraform.yml)
[![03](https://github.com/Joxejaime/devops-portfolio/actions/workflows/03-k8s-gitops.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/03-k8s-gitops.yml)
[![04](https://github.com/Joxejaime/devops-portfolio/actions/workflows/04-observability.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/04-observability.yml)
[![05](https://github.com/Joxejaime/devops-portfolio/actions/workflows/05-ai-reliability-platform.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/05-ai-reliability-platform.yml)
[![06](https://github.com/Joxejaime/devops-portfolio/actions/workflows/06-self-service-platform.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/06-self-service-platform.yml)
[![07](https://github.com/Joxejaime/devops-portfolio/actions/workflows/07-sre-reliability-lab.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/07-sre-reliability-lab.yml)
[![08](https://github.com/Joxejaime/devops-portfolio/actions/workflows/08-disaster-recovery-autopilot.yml/badge.svg?branch=main)](https://github.com/Joxejaime/devops-portfolio/actions/workflows/08-disaster-recovery-autopilot.yml)

### Measured: CI runs on `main`

| Pipeline | Runs | Passed | Typical duration |
|---|---|---|---|
| 01 Secure CI/CD | 12 | 11 | 2m 05s |
| 02 AWS platform (Terraform) | 18 | 17 | 37s |
| 03 Kubernetes GitOps | 8 | 8 | 23s |
| 04 Observability | 7 | 7 | 14s |
| 05 AI reliability | 15 | 15 | 1m 15s |
| 06 Developer platform | 13 | 13 | 22s |
| 07 SRE lab | 10 | 10 | 44s |
| 08 DR autopilot | 16 | 16 | 1m 15s |

Measured on 2026-11-28 from the GitHub Actions API: completed (passed or failed) runs on `main`, duration from run
start to last update, typical = median of the passing runs. Cancelled runs are not counted. Pipelines only run when
their own folder changes. Ninety-nine runs, ninety-seven passed. The two failures: pipeline 01's first run on
2026-10-26, the Trivy gate catching fixable HIGH findings (described in project 1), and pipeline 02 on 2026-11-23, when
its TFLint step could not download its plugin because GitHub rate-limited the anonymous request (that step now
authenticates). The latest run of every pipeline passes.

**Terraform on AWS:** applied and running in Fut In's AWS account, adjusted to what the product needs today
([section 4](#4--applied-fut-in-private-product-deployed)). From 02: the VPC module (with NAT and flow logs made
optional), the state bucket and OIDC bootstrap and the keyless deploy role, with every push to `dev` deployed through
them; one server takes the place of the ECS service and multi-AZ layout until the written scale-up conditions are met.
From 08: the restore-and-verify backups, the S3 copy and its alarm, and the restore drill, run on the server as shell
scripts. 05's and 06's Terraform is next, planned for Fut In once it reaches 5,000 users.

**Not proven anywhere yet in these eight components:** an Argo CD
sync on a persistent cluster (a sync, self-heal and a running pod on a throwaway kind cluster now run in CI) and the manual
`promote` job of 03 end to end: it ran once on `main` (verified the signature and wrote the image digest into the dev overlay),
but could not open its own pull request because the repository setting that lets Actions create pull requests is off, so I opened
that one by hand (#106, merged after the kind job passed with that digest). Signing is proven (the `publish` job of 01 passes on `main`), and so is
verification: 03's `verify-published-image` job runs `cosign verify` against the newest image 01 published on `main`.
[`projects/00-start-here/docs/PORTFOLIO-GUIDE.md`](projects/00-start-here/docs/PORTFOLIO-GUIDE.md) is the plan
for turning each of those into evidence.

[`ENGINEERING-NOTES.md`](projects/00-start-here/docs/ENGINEERING-NOTES.md) writes up three problems from
building this where the reasoning mattered more than the patch — a Docker layer model that was wrong, a
lint rule worth suppressing on purpose, and a hardening pass Dependabot nearly reverted twice.

---

## Repository layout

The eight folders under `projects/` are the engineering record — one per component, each self-contained.
`showcase/` is the reading view that groups them into the three projects above.

```
devops-portfolio/
├── showcase/                           the three projects, as a reader meets them
├── projects/
│   ├── 00-start-here/                  detailed index, end-to-end diagram, evidence plan
│   ├── 01-secure-cicd-pipeline/        release-tracker service, Dockerfile, scan, SBOM, signing
│   ├── 02-aws-terraform-platform/      Terraform modules (network, ECS service), dev/prod, OIDC
│   ├── 03-k8s-gitops/                  Kustomize overlays, Argo CD apps, policy checker
│   ├── 04-observability-slo/           burn-rate rules, Alertmanager, Grafana, runbooks, game day
│   ├── 05-ai-reliability-platform/     gateway, resilience patterns, k8s, terraform, drill report
│   ├── 06-self-service-platform/       platformctl, policies, terraform module, catalog
│   ├── 07-sre-reliability-lab/         slogen, chaos runner, demo service, game days
│   └── 08-disaster-recovery-autopilot/ drpilot, playbooks, data checks, postmortem drafts
├── .github/workflows/                  one workflow per component, path-filtered to its folder
└── scripts/                            diagram rendering, offline verification
```

GitHub only runs workflows from the repository root, so each pipeline lives in
`.github/workflows/0N-<component>.yml` with a `paths:` filter and that folder as its working directory.

### Branches

| Branch | Role |
|---|---|
| `main` | The only long-lived branch, and always releasable. Images are published and signed from `main` only. |
| work branches | Short-lived, one per change. Tests, linting, security scans and integration checks run on every push and pull request, and Dependabot opens its update PRs against `main`. |

Flow: work branch → pull request into `main` → checks pass → squash merge. There is no `staging` branch here.
In this repository the Terraform apply stays a manual, reviewer-gated workflow run, because nothing here is meant to
stay running. Automated deployment to AWS runs in [Fut In](#4--applied-fut-in-private-product-deployed), where
every push to `dev` is built, scanned and deployed over OIDC and SSM after all checks pass.

Run every offline check for all projects:

```bash
./scripts/verify.sh
```

## Diagrams

Plain SVG files, so GitHub renders them inline with no extra tooling. Colour means role (client, service,
protection, observability, alert, success, cloud), and each diagram carries a legend and a short "in plain words"
explanation. The current SVGs were drawn separately from the Mermaid sources: the `.mmd` files beside them are the
older outline of each diagram, and `scripts/build_schematics.py` would replace the SVGs with the older Mermaid look,
so do not run it unless that is what you want.

## License

MIT, see [`LICENSE`](LICENSE) at the root and each component's `LICENSE`.

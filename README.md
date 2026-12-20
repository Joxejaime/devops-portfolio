# DevOps & Cloud portfolio — Jaime Castillo Araujo

DevOps and cloud engineer in Managua, Nicaragua, open to **remote roles across Latin America** (DevOps, Cloud or AWS,
Platform, and SRE where the job is reliability engineering rather than the pager alone).
[Email](mailto:castilloajosejaime@gmail.com) · [GitHub](https://github.com/Joxejaime) · [LinkedIn](https://www.linkedin.com/in/jaime-castillo-araujo)

I'm a part-time freelance DevOps and cloud consultant since 2023 and co-founder and technical lead of FutIn, which I built and run on AWS. I came from a tech support background, which is why I care about alerts worth waking someone for, runbooks that get used and recovery that has been tested. This repository says plainly what has been run and what has only been written; the [full About me](#about-me) is further down.

**In 30 seconds**

- **Live on AWS:** FutIn runs on Terraform-built servers for dev and production (futin.app since 2026-12-10), deployed by GitHub Actions through keyless OIDC and SSM, with no SSH and no stored keys. 22 production deploys passed in four days.
- **Measured, week to 2026-12-13:** 4,584 requests, 0 server errors, 97.5% under 250 ms, 20 alarms all OK, every nightly backup restored and checked before upload ([numbers and sources](showcase/4-fut-in.md#measured-on-aws)).
- **Failures written up:** an outage drill on 2026-11-30 (alarm fired after 8 min 6 s) and production's launch-day alarms ([postmortem](showcase/evidence/postmortem-2026-12-10-production-bring-up.md)).
- **Not proven:** an outage that affected real users, an Argo CD sync on a persistent cluster, and scale beyond about 20 accounts ([the full list](#what-is-proven-and-what-is-not)).

**Skills, with where each one runs.** FutIn first, because it is the real product. *Live* means running on AWS now;
*rehearsed* means applied once and switched off; *CI* means it runs in GitHub Actions; *written* means not run yet.

| Skill | Where it runs | Status |
|---|---|---|
| AWS | FutIn: EC2, VPC, ECR, S3, Parameter Store, CloudWatch, Route 53, Lambda, IAM with OIDC | Live |
| Terraform | FutIn: dev and production, plan on every push, manual apply in a GitHub Environment, Checkov and TFLint | Live |
| CI/CD | FutIn: GitHub Actions builds, tests, scans and deploys over OIDC and SSM, then smoke-tests over HTTPS | Live |
| Docker | FutIn: the API, PostgreSQL and Caddy run in Docker Compose on each server; hardened image with a Trivy gate | Live |
| Serverless | FutIn: an uptime probe Lambda behind the `app-down` alarm; a wake-up Lambda that starts the paused dev server | Live |
| Monitoring and SLOs | FutIn: 20 CloudWatch alarms, two SLOs, burn-rate alarms. [04](projects/04-observability-slo): Prometheus, Alertmanager, Grafana | Live / CI |
| Backups and disaster recovery | FutIn: every nightly backup restored and checked before upload, restore drills. [08](projects/08-disaster-recovery-autopilot): recovery playbooks | Live / CI |
| Load balancing and scaling | FutIn's next environment: ECS Fargate behind an ALB with autoscaling, RDS, the newest backup loaded and checked | Rehearsed once (2026-12-14) |
| Kubernetes | [03](projects/03-k8s-gitops): Argo CD sync and self-heal on a kind cluster. FutIn: EKS module and manifests with an HPA, PDB and network policy | CI / Written |
| Networking and security | FutIn: own VPC, no SSH (port 22 closed), no stored keys, encrypted database connections, a pen test with 119 of 119 attacks blocked | Live |
| Python and Bash | FutIn's deploy, backup and drill scripts in Bash. Components 05 to 08 in Python | Live / CI |
| Configuration | FutIn's servers are set up by Terraform user data and changed over SSM Run Command | Live |

Not here yet: centralized logs (FutIn keeps structured JSON logs with request IDs on each server), Ansible, Chef or
Puppet, and Azure or GCP.

**Three projects covering the path from a commit to a deployed service, staying up under failure, and
recovering with evidence.** Built as eight self-contained components, each with its own tests, docs, diagrams and
CI pipeline. All eight run on GitHub Actions and the latest run of each passes; the three failures in their history
are [listed below](#measured-ci-runs-on-main). A real product, [FutIn](#4--applied-futin-private-product-deployed),
runs live on AWS using several of them.

`Terraform` `Kubernetes` `AWS` `GitHub Actions` `Docker` `Prometheus` `Argo CD` `Python`

## Strongest evidence first

| Evidence | What happened | Read more |
|---|---|---|
| **A real product, live on AWS** | FutIn, which I co-founded, runs on one EC2 host with Terraform and is deployed by GitHub Actions through keyless OIDC and SSM (no SSH). Production went live on 2026-12-10 at futin.app with the closed test's accounts copied from dev (every table's count checked) and now has 20 accounts and 9 matches. The Android app is in Google Play's closed test with 12 testers (since 2026-12-11). Seven days to 2026-12-13, dev and production together: 4,584 requests, 0 server errors, 97.5% under 250 ms (the target is 95%), about 3.5% average CPU, production 100% healthy on a Route 53 check since 2026-12-11, $17.30 of usage in 33 days (about $0.52 a day, about $0.98 with both servers), all covered by AWS credits | [FutIn](showcase/4-fut-in.md) |
| **A failure drilled on the real server** | On 2026-11-30 I stopped the API on purpose. The `app-down` alarm fired 8 min 6 s later and the site was back about 5 s after I started it, with no data lost. A read-only load test sent about 113,000 requests with 0 errors and a p99 of 25 ms | [Drill results](showcase/4-fut-in.md#the-drill-on-2026-11-30) |
| **Alerts tested like code** | Burn-rate alerts are generated from one SLO file. CI injects 50% errors into a real Prometheus stack: the alert fires 180 s later and reaches the pager route. The same method runs on FutIn, where twelve burn-rate alarms (six on dev, six on production) are deployed and none has fired; real traffic is still too low | [04](projects/04-observability-slo) |
| **Keyless AWS delivery** | OIDC instead of stored keys, one role per environment, a plan on every push and a manual apply inside a GitHub Environment. Applied to a real AWS account. The first apply and the first deploy each failed on something `validate` cannot see; both fixes are written up | [02](projects/02-aws-terraform-platform) |
| **Backups that are checked** | Every nightly backup is restored into a scratch database and verified before it is uploaded: all 32 nights still kept on dev (2026-11-13 to 2026-12-14) and 4 of 4 on production since 2026-12-11, none missing. A restore drill from the S3 copy passed on the server | [08](projects/08-disaster-recovery-autopilot) |
| **Gates that stop things** | The Trivy gate failed its first real run on four fixable HIGH CVEs. The fix was removing the package installers, not suppressing the finding. 141 CI runs on `main`, 138 passed, and each of the 3 failures is explained | [01](projects/01-secure-cicd-pipeline) |

**Not proven yet**, in the same plain terms: no real incident has happened; an Argo CD sync on a persistent cluster
(it runs on a throwaway kind cluster in CI); production under real traffic (live at futin.app since 2026-12-10, the Play closed-test build points at it, and it served 1,941 requests in its first four days, which is small); request-level numbers at real scale (4,584 requests across both environments in the week to 2026-12-13); the app on iPhone and on more than one Android phone (it has been checked on one real Android phone); Google sign-in on a phone (it works on the web in production), Apple sign-in and a real
store purchase. The full list is [further down](#what-is-proven-and-what-is-not).

---

## What is proven, and what is not

Nothing here is claimed unless it has been run. Each component README has its own table of what has and has not been verified.

- **[01](projects/01-secure-cicd-pipeline) Secure CI/CD.** Trivy gate caught four fixable HIGH CVEs on its first run; image published by digest with a keyless cosign signature and provenance. *Ran on:* GitHub Actions; gate structure reused in FutIn.
- **[02](projects/02-aws-terraform-platform) AWS platform.** Keyless OIDC deploy and plan/apply pipeline applied to a real AWS account (adapted, in FutIn); 7 `terraform test` runs. *Ran on:* GitHub Actions; real AWS. *Not yet proven:* The ECS Fargate and multi-AZ layout has never been applied.
- **[03](projects/03-k8s-gitops) Kubernetes GitOps.** Argo CD sync and self-heal with the published image on a throwaway kind cluster; `cosign verify` of the published image. *Ran on:* GitHub Actions. *Not yet proven:* A persistent cluster; the `promote` job end to end (its last step is blocked by a repository setting).
- **[04](projects/04-observability-slo) Observability.** A real injected fault fires the burn-rate alert in 180 s and it reaches the pager route; 8 rule scenarios; the SLO method runs on FutIn. *Ran on:* GitHub Actions; FutIn (CloudWatch). *Not yet proven:* No alarm has fired on real traffic; metrics and alerts only, no logs or tracing.
- **[05](projects/05-ai-reliability-platform) AI reliability.** With the primary provider failing 100% of calls, 100% of requests were still answered through the fallback and the circuit closed by itself. *Ran on:* GitHub Actions. *Not yet proven:* Providers are mocks; its Terraform has not been applied.
- **[06](projects/06-self-service-platform) Developer platform.** Scaffold, validate and generated-tests round trip; every policy rule has a mutation test. *Ran on:* GitHub Actions. *Not yet proven:* Its Terraform has not been applied.
- **[07](projects/07-sre-reliability-lab) SRE lab.** One SLO file drives the rules; 34 tests including live chaos experiments; the game-day method is used on FutIn. *Ran on:* GitHub Actions; method on FutIn. *Not yet proven:* The chaos runner has not run against AWS.
- **[08](projects/08-disaster-recovery-autopilot) DR autopilot.** 92 tests against a real PostgreSQL; three recovery drills with committed postmortem drafts; its backup ideas run on FutIn as shell scripts. *Ran on:* GitHub Actions; FutIn. *Not yet proven:* The `drpilot` service itself is not deployed; no real incident, so no real postmortem.

Fuller tables (the checks that ran, what FutIn reuses, CI run counts) are in [Evidence in detail](#evidence-in-detail).

---

## 1 · [Delivery platform](showcase/1-delivery-platform.md)

[![From a commit to an on-call page](showcase/schematics/1-delivery-platform.svg)](showcase/1-delivery-platform.md)

One service followed from a commit to an on-call page. A pipeline that refuses to ship a vulnerable image,
a multi-AZ AWS platform designed to deploy without stored cloud keys, GitOps promotion by pull request, and error-budget
SLO alerting with runbooks. Its Terraform and keyless OIDC deploy are applied on a real AWS account and running in
FutIn (section 4), on one host rather than the multi-AZ layout.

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

## 4 · Applied: FutIn (private product, deployed)

[![FutIn architecture: clients reach Caddy, the API and PostgreSQL on one EC2 host per environment (dev and production); GitHub Actions pushes to ECR through OIDC and deploys over SSM; nightly backups go to S3](showcase/schematics/4-pickup-football.svg)](showcase/4-fut-in.md)

The same practices on a real product I co-founded: **FutIn** (formerly Juega App), a free iOS and Android app that
organizes pickup football matches. I own its infrastructure, delivery pipeline, monitoring, backups and drills, which is
the work I want to do. It is **live on an AWS EC2 instance that I created and configured**, with Terraform
adapted from component 02, and every push to `dev` is deployed to it by GitHub Actions. Test users are using it now
(a closed test, not a public release). `dev` is the test and demo environment (since 2026-12-14 it is set to pause itself when idle and wake from a private link; applied, and it paused itself once on 2026-12-14; the wake-up is not yet timed); `main` is production, applied with Terraform on 2026-12-10
and live at futin.app. It started with the closed test's accounts (copied from dev, counts checked) and has 20 accounts now; the Play closed-test build points at it. The Android app is in Google Play's closed test with 12 testers (since 2026-12-11); the iPhone app waits on an Apple developer account. The source is private; the
architecture, the decisions and the evidence are public.

| Measured on AWS, 7 days to 2026-12-13 (dev and production) | |
|---|---|
| Uptime (Route 53 HTTPS check, 16 locations) | Dev 99.98% of samples healthy; production 100% healthy from 2026-12-11 (91.2% on launch day, 2026-12-10) |
| Host CPU (`t3.micro`) | Dev 3.5% average, 29.9% peak; production 3.4% average, 48.0% peak |
| Requests | 4,584 requests (dev 2,643, production 1,941), 0 server errors, 97.5% under 250 ms (the target is 95%) |
| Cost | $17.30 of usage in 33 days, about $0.52 a day and about $0.98 with both servers, all covered by AWS credits (dev is now set to pause when idle; the saving is not measured yet) |
| Backups | All 32 nightly backups still in S3 are verified on dev (kept 30 days) and 4 of 4 on production, none missing |
| Alarms | 20, all OK on 2026-12-14; the only ones that fired were production's three at its bring-up on 2026-12-10, and no burn-rate alarm has fired |
| Outage drill, 2026-11-30 | Alarm fired after 8 min 6 s; site back about 5 s after the API was restarted |
| Load test, 2026-11-30 | About 113,000 requests, 0 errors, p99 25 ms (cheap read routes only) |
| Tests | 361 API and 229 mobile, CI green on `dev` on 2026-12-14 |
| Pen test, 2026-12-08 (production stack on a development PC, not AWS) | 119 of 119 attacks blocked (sign-in, access between groups, injection, uploads, races, exposure), 0 server errors |

**Not yet proven:** request-level numbers at real scale (4,584 requests in a week across both environments), an alert for an outage that affected users, production under a larger group of users, and the
app on iPhone and on more than one Android phone.

→ [What I did as the DevOps engineer, the full evidence, the cost decision, what CI and the first deploy caught, and what is not yet proven](showcase/4-fut-in.md)

---

## About me

I'm a DevOps and cloud engineer. I've worked as a **freelance DevOps and cloud consultant (part-time) since 2023**, and
I'm **co-founder and technical lead of FutIn** (section 4), which I built and run on AWS. I came from a tech
support background.

That background is where this portfolio comes from. Time on the receiving end of outages teaches you which alerts
are worth waking someone for, why a runbook matters more than a dashboard, and how much of an incident is
communication rather than terminal commands. These projects are the next step: building the delivery pipelines,
the infrastructure and the recovery tooling that decide whether a support queue is calm or on fire.

This repository is deliberately explicit about what has actually been run versus what has only been written. I'd
rather be hired on what I can defend.

### How this was built

I build this with Claude Code, Anthropic's AI coding tool, under strong human oversight. Claude is the working
tool; the decisions, the review and the control are mine. I decide what gets built and what each component has to
prove, review the changes, check the repositories, decide what to fix or move, and run and debug the results. I keep
a human hand on security and control throughout. The results in the tables come from checks that actually
ran, in GitHub Actions, on the real AWS server or locally. Anything not yet run is listed as not proven.

---

## Evidence in detail

### What each component's checks cover

| Component | Checks that have run | Where |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline) Secure CI/CD | Lint, 15 unit tests, hadolint, gitleaks, image build, container smoke test, Trivy gate, SBOM, GHCR publish by digest, cosign keyless signature, provenance attestation | GitHub Actions |
| [02](projects/02-aws-terraform-platform) AWS platform | `fmt`, module wiring check, `init` + `validate` for bootstrap/dev/prod, 7 `terraform test` runs on the network module (mocked provider), TFLint, Checkov (21 findings triaged) | GitHub Actions |
| [03](projects/03-k8s-gitops) Kubernetes GitOps | `kustomize build`, strict kubeconform validation, policy checks on both overlays, 15 policy tests, Argo CD sync and self-heal with the real image on a kind cluster, `cosign verify` of the published image | GitHub Actions |
| [04](projects/04-observability-slo) Observability | Drift check, promtool config and rule checks, 8 alert-rule scenarios, amtool, compose validation; a live stack where an injected fault fires `AvailabilityFastBurn` and the alert reaches the pager route (CI job `stack_drill.py`; one earlier run recorded in `docs/evidence/e2e-run.md`) | GitHub Actions |
| [05](projects/05-ai-reliability-platform) AI reliability | 46 unit and end-to-end tests, image build and scan, Terraform checks; a compose-stack drill in which the primary provider's outage opens the circuit and fires the alert (the first drill ran locally and its evidence is committed) | GitHub Actions |
| [06](projects/06-self-service-platform) Developer platform | 32 tests, scaffold → validate → generated-tests round trip, Terraform checks | GitHub Actions |
| [07](projects/07-sre-reliability-lab) SRE lab | Lint, SLO validation, 34 tests including live chaos experiments, promtool rule checks | GitHub Actions |
| [08](projects/08-disaster-recovery-autopilot) DR autopilot | Lint, playbook validation, 92 pytest tests (91 pass and 1 is skipped on GitHub's runners, which cannot bind IPv6 loopback) against a real PostgreSQL 16 server, three recovery drills with their postmortem drafts committed | GitHub Actions |

### Running live in FutIn

[FutIn](#4--applied-futin-private-product-deployed) is a deployed product that reuses these components.
These pieces run today on the instance I created and configured, and the checks behind them pass in that product's
CI and deploy. That is evidence for the practices, not for the eight folders above, which are unchanged: FutIn's
versions are adapted copies in a private repository, and its deployed environments are `dev` and production.

| Component | Used in FutIn | Not used there |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline) Secure CI/CD | Same gate structure: hadolint, gitleaks, Trivy at HIGH/CRITICAL, SBOM, and a deploy job that waits for every other check. The "remove the package managers from the image" fix was reused after Trivy found 10 HIGH findings inside the bundled `npm` | cosign signing, provenance, publishing by digest |
| [02](projects/02-aws-terraform-platform) AWS platform | The VPC module (with NAT and flow logs made optional), the state bucket and OIDC provider bootstrap, the OIDC deploy role with no stored keys, TFLint and Checkov. **Applied to a real AWS account** and deployed through; since 2026-11-28 infrastructure changes also go through a plan-on-every-push, manual-apply workflow in a GitHub Environment | The ECS service module and multi-AZ layout as written here (FutIn has its own ECS stage, rehearsed once on dev and switched off), and this project's production environment |
| [03](projects/03-k8s-gitops) Kubernetes GitOps | Nothing | Everything: FutIn runs on one host with Docker Compose |
| [04](projects/04-observability-slo) Observability | The SLO method: two written objectives, an error-budget policy, request metrics by route with the PromQL to measure them, an uptime probe with an `app-down` alarm, and, since 2026-11-30, request counts sent to CloudWatch every minute with burn-rate alarms on them (six per environment, twelve in all) | The Prometheus, Alertmanager and Grafana stack (it runs in CI, where a real fault fires the alert; FutIn uses CloudWatch alarms instead). The burn-rate alarms are deployed and evaluating but have not fired, because real traffic is too low |
| [05](projects/05-ai-reliability-platform) AI reliability | Nothing yet: its ECS Fargate, ALB and autoscaling Terraform is planned for FutIn once it reaches 5,000 users | Everything today |
| [06](projects/06-self-service-platform) Developer platform | Nothing yet: its per-service environment module is planned for FutIn once it reaches 5,000 users | Everything today |
| [07](projects/07-sre-reliability-lab) SRE lab | The game-day method (hypothesis, injection, observation, verdict, follow-ups). Two game days ran on a development PC (crashes, memory runaway, spoofed addresses, load, then damaged backups and broken live data), and a third drill ran on the AWS server on 2026-11-30 (stopping the API, plus a load test). One finding is live: a CloudWatch low-CPU-credits alarm on the instance | The chaos runner and simulator code |
| [08](projects/08-disaster-recovery-autopilot) DR autopilot | The ideas, adjusted into shell scripts and **deployed on the instance** (a verified backup with a manifest every night at 03:15 UTC from 2026-11-12; 32 nights are still in S3 and all pass, and production has 4 since 2026-12-11): restore every backup into a scratch database, verify checksum and row counts, refuse suspect data, a restore drill before any real restore; CI proves the refusals on every push. A drill from the S3 copy has passed on the server, and an alarm fires if no verified backup reaches S3 for 26 hours. Also runbooks per alarm, RPO/RTO, a postmortem template | The `drpilot` service as written (its logic runs as the shell scripts instead); no real incident has happened, so no postmortem has been written from one |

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
| 01 Secure CI/CD | 17 | 16 | 2m 07s |
| 02 AWS platform (Terraform) | 24 | 23 | 37s |
| 03 Kubernetes GitOps | 15 | 14 | 27s |
| 04 Observability | 11 | 11 | 16s |
| 05 AI reliability | 20 | 20 | 1m 18s |
| 06 Developer platform | 17 | 17 | 21s |
| 07 SRE lab | 14 | 14 | 44s |
| 08 DR autopilot | 23 | 23 | 1m 13s |

Measured on 2026-12-14 from the GitHub Actions API: completed (passed or failed) runs on `main`, duration from run
start to last update, typical = median of the passing runs. Cancelled runs are not counted. Pipelines only run when
their own folder changes. One hundred and forty-one runs, one hundred and thirty-eight passed. The three failures:
- pipeline 01's first run on 2026-10-26, the Trivy gate catching fixable HIGH findings (described in project 1);
- pipeline 02 on 2026-11-23, when its TFLint step could not download its plugin because GitHub rate-limited the
  anonymous request (that step now authenticates);
- pipeline 03 on 2026-11-30, the first manual `promote` run: it verified the signature and pinned the image digest, then
  could not open its pull request because the repository setting that lets Actions create pull requests is off.

The latest run of every pipeline passes.

### Terraform on AWS

Applied and running in FutIn's AWS account, adjusted to what the product needs today
([section 4](#4--applied-futin-private-product-deployed)). From 02: the VPC module (with NAT and flow logs made
optional), the state bucket and OIDC bootstrap and the keyless deploy role, with every push to `dev` deployed through
them; one server takes the place of the ECS service and multi-AZ layout until the written scale-up conditions are met. That next
stage (ECS Fargate, load balancer and RDS) is built in FutIn, was rehearsed once on dev and is kept switched off.
From 08: the restore-and-verify backups, the S3 copy and its alarm, and the restore drill, run on the server as shell
scripts. 05's and 06's Terraform is next, planned for FutIn once it reaches 5,000 users.

### Not proven anywhere yet in these eight components

An Argo CD sync on a persistent cluster (a sync, self-heal and a running pod on a throwaway kind cluster run in CI) and the
manual `promote` job of 03 end to end: it ran once on `main` (verified the signature and wrote the image digest into the dev
overlay), but could not open its own pull request because the repository setting that lets Actions create pull requests is
off, so I opened that one by hand (#106, merged after the kind job passed with that digest). Signing is proven (the `publish`
job of 01 passes on `main`), and so is verification: 03's `verify-published-image` job runs `cosign verify` against the
newest image 01 published on `main`.
[`projects/00-start-here/docs/PORTFOLIO-GUIDE.md`](projects/00-start-here/docs/PORTFOLIO-GUIDE.md) is the plan
for turning each of those into evidence.

[`ENGINEERING-NOTES.md`](projects/00-start-here/docs/ENGINEERING-NOTES.md) writes up three problems from
building this where the reasoning mattered more than the patch — a Docker layer model that was wrong, a
lint rule worth suppressing on purpose, and a hardening pass Dependabot nearly reverted twice.

---

## Repository layout

The eight folders under `projects/` are the engineering record — one per component, each self-contained.
`showcase/` is the reading view that groups them into the three projects above, plus the applied FutIn page.

```
devops-portfolio/
├── showcase/                           the three projects and FutIn, as a reader meets them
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
A ruleset on `main` enforces it: a pull request and a passing check, with no force push or deletion. In this repository the Terraform apply stays a manual, reviewer-gated workflow run, because nothing
here is meant to stay running. Automated deployment to AWS runs in
[FutIn](#4--applied-futin-private-product-deployed), where every push to `dev` is built, scanned and deployed over OIDC
and SSM after all checks pass.

Run every offline check for all projects:

```bash
./scripts/verify.sh
```

## Diagrams

Plain SVG files, so GitHub renders them inline with no extra tooling. Colour means role (client, service,
protection, observability, alert, success, cloud), and each diagram carries a legend and a short "in plain words"
explanation. The current SVGs were drawn separately from the Mermaid sources: the `.mmd` files beside them are the
older outline of each diagram. `scripts/build_schematics.py` would replace the SVGs with the older Mermaid look, so it
refuses to run unless you pass `--overwrite-svgs`.

## License

MIT, see [`LICENSE`](LICENSE) at the root and each component's `LICENSE`.

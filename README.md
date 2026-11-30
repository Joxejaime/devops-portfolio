# DevOps & Cloud portfolio — Jaime Castillo Araujo

**Three projects covering the path from a commit to a deployed service, staying up under failure, and
recovering with evidence.** Built as eight self-contained components, each with its own tests, docs, diagrams and
CI pipeline. All eight run on GitHub Actions and the latest run of each passes; the one failure in their history is
listed below. A real product, [Fut In](#4--applied-fut-in-private-product-deployed), runs live on AWS using
several of them.

`Terraform` `Kubernetes` `AWS` `GitHub Actions` `Docker` `Prometheus` `Argo CD` `Python`

## Highlights

- **A real product on AWS:** Fut In, which I co-founded, runs on EC2 with Terraform, keyless GitHub Actions deploys over
  SSM (no SSH) and nightly backups that are restored and checked before they count. [Evidence](showcase/4-fut-in.md).
- **Measured, not claimed:** 100% uptime over 7 days to 2026-11-28 on a Route 53 check from 16 locations, 1.9% average CPU,
  about $0.45 a day.
- **Tested:** 330 API and 208 mobile tests in Fut In, and tests or checks in each of the eight components.
- **Secure by default:** in components 01 and 02 and in Fut In, every action is pinned to a commit SHA, and Trivy, gitleaks and hadolint gates and short-lived OIDC credentials are used.
- **Honest about gaps:** what has not been run is listed in [what is proven, and what is not](#what-is-proven-and-what-is-not).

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

[![Fut In architecture: clients reach Caddy, the API and PostgreSQL on one EC2 host; GitHub Actions pushes to ECR through OIDC and deploys over SSM; nightly backups go to S3](showcase/schematics/4-pickup-football.svg)](showcase/4-fut-in.md)

The same practices on a real product I co-founded: **Fut In** (formerly Juega App), a free iOS and Android app that
organizes pickup football matches. It is **live on an AWS EC2 instance that I created and configured**, with Terraform
adapted from component 02, and every push to `dev` is deployed to it by GitHub Actions. Test users are using it now
(a closed test, not a public release). `dev` is deployed today; `main` is the production branch, written in Terraform
and wired into the pipeline but deliberately switched off until the store release. The source is private; the
architecture, the decisions and the evidence are public.

| Measured on AWS, 7 days to 2026-11-28 | |
|---|---|
| Uptime (Route 53 HTTPS check, 16 locations) | 100% healthy |
| Host CPU (`t3.micro`) | 1.9% average, 16.8% peak |
| Cost | About $0.45 a day |
| Tests | 330 API and 208 mobile, CI green on `dev` |

**Not yet proven:** request-level numbers from real users, an alert for a real outage, a deploy from `main`, and the
app on real devices.

→ [Full evidence, the cost decision, what CI and the first deploy caught, and what is not yet proven](showcase/4-fut-in.md)


---

## What is proven, and what is not

Nothing here is claimed unless it has been run. Each component README ends with its own
**Verification status** table.

| Component | Checks that have run | Where |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline) Secure CI/CD | Lint, 15 unit tests, hadolint, gitleaks, image build, container smoke test, Trivy gate, SBOM, GHCR publish by digest, cosign keyless signature, provenance attestation | GitHub Actions |
| [02](projects/02-aws-terraform-platform) AWS platform | `fmt`, module wiring check, `init` + `validate` for bootstrap/dev/prod, TFLint, Checkov (21 findings triaged) | GitHub Actions |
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
| [04](projects/04-observability-slo) Observability | The SLO method: two written objectives, error-budget policy, request metrics by route, with the PromQL to measure them, plus an uptime probe and an `app-down` alarm that emails when the site stops answering | The Prometheus, Alertmanager and Grafana stack; the PromQL has never run against a live Prometheus, so nothing alerts on burn rate |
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
sync on a real cluster, Grafana rendering the dashboard, the Docker Compose stacks, and `cosign verify` against the
published image. Signing is proven (the `publish` job of 01 passes on `main`); verification is wired into 03's
`promote` job, which only runs when started by hand and has never been run.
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

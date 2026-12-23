# Jaime Castillo Araujo · DevOps and cloud engineer

I design, build and operate the delivery pipeline, the AWS infrastructure and the monitoring of a live product.
This repository shows that work, and the proof for each claim.
I live in Managua, Nicaragua. I am available for **remote roles across Latin America** (DevOps, Cloud, Platform, SRE).
[Email](mailto:castilloajosejaime@gmail.com) · [LinkedIn](https://www.linkedin.com/in/jaime-castillo-araujo) · [About me](#about-me)

`AWS` `Terraform` `Ansible` `Kubernetes` `GitHub Actions` `Docker` `Argo CD` `Prometheus` `OpenTelemetry Collector` `Python`

## In 60 seconds

| | |
|---|---|
| **A live product** | I co-founded [FutIn](showcase/4-fut-in.md). It runs on AWS. Terraform builds it, and GitHub Actions deploys it with no stored keys and no SSH. In the week to 2026-12-19: 1,109 requests, 0 server errors, 98.4% under 250 ms |
| **Failures, practised** | I stopped its API on purpose. The alarm started after 8 min 6 s. The site was back about 5 s after the restart ([drill](showcase/4-fut-in.md#the-drill-on-2026-11-30)) |
| **Backups that restore** | Each night, the system restores the backup and checks it before the upload. Result on 2026-12-20: 26 of 26 on dev and 10 of 10 on production ([how](projects/08-disaster-recovery-autopilot/README.md)) |
| **Eight tested components** | Delivery, AWS, Kubernetes, observability, AI gateway, developer platform, SRE and disaster recovery. Each component has its own pipeline |

| Time you have | Read this |
|---|---|
| 2 minutes | [FutIn, the live product](showcase/4-fut-in.md) |
| 10 minutes | Also [secure delivery](projects/01-secure-cicd-pipeline/README.md) and [observability](projects/04-observability-slo/README.md) |
| An interview with me | [What is proven, and what is not](#what-is-proven-and-what-is-not) |
| Technical detail | [Evidence in detail](#evidence-in-detail) |

### Words used on this page

| Word | Meaning |
|---|---|
| CI/CD pipeline | An automatic process. It tests each change, then builds and releases it |
| Terraform, Ansible | Tools that create cloud servers and networks (Terraform) and configure servers (Ansible) from code. People review that code like any other change |
| Kubernetes, Argo CD, GitOps | Kubernetes runs containers on many machines. Argo CD keeps it the same as the code in Git. This method is GitOps |
| Keyless deploy (OIDC) | The pipeline gets short-term access from AWS. No password or key is stored |
| SLO | Service level objective: a written target, for example "99.5% of requests succeed" |
| Error budget, burn rate | The failures that the target permits, and how fast they are used. A fast burn sends an alarm |
| Page, ticket | A page calls a person now. A ticket is work for the next working day |
| Drill, game day | A planned test. I break something on purpose and measure the recovery |
| Rollback | A return to the last good release |
| Postmortem | A report after an incident: what occurred, why, and what changes next |
| p95, p99 | 95% (or 99%) of requests were faster than this time |
| dev, production | The test environment, and the environment that real users use |

---

## FutIn: the live product

[![FutIn architecture: clients reach Caddy, the API and PostgreSQL on one EC2 host per environment (dev and production); GitHub Actions pushes to ECR through OIDC and deploys over SSM; nightly backups go to S3; CloudWatch watches both and emails alarms](showcase/schematics/4-pickup-football.svg)](showcase/4-fut-in.md)

FutIn (previously Juega App) is a free iOS and Android app. It organizes pickup football matches. I co-founded it.
I own its infrastructure, delivery pipeline, monitoring, backups and drills. That is the work I want to do.

It runs on an AWS EC2 server that I created and configured. Its Terraform comes from component 02, with changes.
GitHub Actions deploys each push to `dev` to that server. Test users use it now. This is a closed test, not a public release.

FutIn has two environments:

- **`dev`** is the test and demo environment. Since 2026-12-14 it pauses itself when nobody uses it, and a private
  link wakes it. This is applied: it paused itself once on 2026-12-14, and a deploy woke it in about 31 s. The time
  to wake it from the link is not measured yet.
- **Production** (`main`) went live at futin.app on 2026-12-10, applied with Terraform. It started with the accounts
  of the closed test, copied from dev with the counts checked. It had 20 accounts on 2026-12-14. The Play closed-test
  build uses it.

The Android app is in the Google Play closed test with 12 testers (since 2026-12-11). The iPhone app needs an Apple
developer account first. The source code is private. The architecture, the decisions and the evidence are public.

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

<sub>A script makes this table from a [dated snapshot](scripts/scorecard/README.md). CI fails when the two are different.</sub>

| Also measured | |
|---|---|
| Uptime (Route 53 HTTPS check, 16 locations) | Dev: 99.98% of samples healthy. Production: 100% healthy from 2026-12-11 (91.2% on launch day, 2026-12-10) |
| Cost | $17.30 of usage in 33 days: about $0.52 a day, and about $0.98 a day with both servers. AWS credits paid all of it. Dev now pauses when idle, which saves at most about $0.29 a day |
| Alarms that have fired | The three alarms of production, at its start on 2026-12-10. No burn-rate alarm has fired |
| Outage drill, 2026-11-30 | The alarm started after 8 min 6 s. The site was back about 5 s after the API restart. Since 2026-12-21 production checks every minute; that is not measured yet |
| Lost dev server, 2026-12-21 | Rebuilt four times. Before the fixes: scripts 15:32, Ansible 36:34 (with 2 manual restores). After the fixes: scripts 12:52, Ansible 7:50 (no manual fix) ([the four runs](projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)) |
| Load test, 2026-11-30 | About 113,000 requests, 0 errors, p99 25 ms (only low-cost read routes) |
| Tests | 361 API and 229 mobile. CI passed on `dev` on 2026-12-14 |
| Pen test, 2026-12-08 (production stack on a development PC, not AWS) | 119 of 119 attacks blocked (sign-in, access between groups, injection, uploads, races, exposure), 0 server errors |

**Not proven yet:** request numbers at real scale (1,109 requests in a week across both environments), an alarm for an
outage that affected users, the detection time of the faster outage alarm (live in production since 2026-12-21, not measured), production with a larger group of users, and the app on iPhone and on more than one Android phone.

→ [The full FutIn page: my DevOps work, all the evidence, the cost decision, what CI and the first deploy found, and what is not proven](showcase/4-fut-in.md)

---

## Strongest evidence

| Evidence | What occurred |
|---|---|
| **[Releases rolled back with no lost request](projects/03-k8s-gitops/README.md#the-production-drill)** | On a test cluster with three zones in CI, a person must approve production. A `git revert` returned the old release in 11 s. All 579 requests sent during that time got an answer |
| **[A three-zone AWS platform: built, broken and deleted](projects/02-aws-terraform-platform/docs/aws-drill.md)** | On a real AWS account, ECS rolled back a broken release automatically. It replaced a stopped task in 59 s. All 909 requests sent during that time got an answer |
| **[From an alert to the failed request](projects/04-observability-slo/README.md)** | CI injects 50% errors. The page arrives in less than 3 minutes. A failed request is followed from its log line to its trace |
| **[Alerts that fire, and stay quiet when they should](projects/07-sre-reliability-lab/README.md#evidence-the-alerts-for-real)** | Faults held for 15 minutes send the correct page. They stop the ticket for the same fault, and they do not affect the other objective |
| **[A gate that stopped a release](projects/01-secure-cicd-pipeline/README.md)** | The first real scan failed on four fixable HIGH vulnerabilities. I removed the package installers. I did not hide the finding |
| **[Real numbers, judged](projects/07-sre-reliability-lab/reports/futin-slo-2026-12-07_13.md)** | A week of FutIn traffic showed two gaps. The fast alarm had enough requests for a decision only 5% of the time. Nothing monitors latency |
| **[A postmortem, and a tool tested against it](projects/08-disaster-recovery-autopilot/postmortems/evaluations/futin-2026-12-10.md)** | I replayed three real alarms. This showed what the tool misses. It also showed that my own postmortem had one alarm wrong |
| **[Decisions written down](showcase/decisions/README.md)** | Four decision records and a [capacity and cost model](showcase/capacity-and-cost.md). Each one says what would change the choice |

**Not proven yet:** an outage that affected real users, a Kubernetes cluster that stays up, and scale above about 20 accounts.
The [full list](#what-is-proven-and-what-is-not) is below.

---

## How the parts fit together

[![Start, build, provision, release, observe, stay up, rehearse, recover](projects/00-start-here/docs/schematics/01-lifecycle.svg)](projects/00-start-here/README.md#one-lifecycle)

The eight components are the stages of one software delivery lifecycle. They are not separate demos. The image that
01 signs is the image that 03 promotes, 04 monitors and 08 puts back after a server loss. FutIn runs some of these
stages for real: [which stages, and which not](#running-live-in-futin).

The [showcase](showcase/README.md) groups the eight components into three projects.

### 1 · [Delivery platform](showcase/1-delivery-platform.md)

[![From a commit to an on-call page](showcase/schematics/1-delivery-platform.svg)](showcase/1-delivery-platform.md)

One service, from a commit to an on-call page:

- The pipeline does not release an image with a known vulnerability.
- The AWS platform uses more than one zone, and it deploys with no stored cloud keys.
- GitOps promotes each release through a pull request.
- Error-budget alerts with runbooks monitor the service.

The Terraform and the keyless OIDC deploy run on a real AWS account in FutIn. FutIn uses one server, not the
multi-zone layout.

*The Trivy gate failed its first real run on four fixable HIGH CVEs in the base image. The fix: remove the package
installers and simplify the runtime. Now the scanned image is the same image that runs.*

`GitHub Actions` `Docker` `Trivy` `cosign` `Terraform` `ECS Fargate` `IAM OIDC` `Kustomize` `Argo CD` `Prometheus` `OpenTelemetry Collector` `Loki` `Tempo`
→ components [01](projects/01-secure-cicd-pipeline/README.md) · [02](projects/02-aws-terraform-platform/README.md) · [03](projects/03-k8s-gitops/README.md) · [04](projects/04-observability-slo/README.md)

### 2 · [Reliability and recovery](showcase/2-reliability-and-recovery.md)

[![What happens when it breaks: stay up, prove it, recover](showcase/schematics/2-reliability-and-recovery.svg)](showcase/2-reliability-and-recovery.md)

One question: what occurs when something breaks? Three answers:

- **Stay up (05).** A gateway continues to answer when its AI provider fails.
- **Prove it (07).** A lab sets reliability targets as numbers, and it tests failures against them.
- **Recover (08).** An autopilot controls the recovery. Then it writes the postmortem draft from what it saw.

*In a simulated full outage of the primary provider, all 180 requests succeeded through the fallback. A 5% error rate
sends a page after 18 minutes, when 2.2% of the monthly error budget is used. That delay is a design decision, not an accident.*

`Python` `Prometheus` `Alertmanager` `PostgreSQL` `chaos experiments` `circuit breakers` `SLOs`
→ components [05](projects/05-ai-reliability-platform/README.md) · [07](projects/07-sre-reliability-lab/README.md) · [08](projects/08-disaster-recovery-autopilot/README.md)

### 3 · [Developer platform](showcase/3-developer-platform.md)

[![Make the secure path the easy path](showcase/schematics/3-developer-platform.svg)](showcase/3-developer-platform.md)

A paved road. One command makes a service that is ready for production and obeys every guardrail. The same rules
check any existing repository, and they name each failed rule by its ID.

*Each policy rule has a mutation test. The test breaks one thing, and it expects the checker to name that rule.*

`Python` `Jinja2` `Terraform` `Kubernetes` `policy-as-code` `OIDC`
→ component [06](projects/06-self-service-platform/README.md)

---

## What is proven, and what is not

I claim nothing that has not run. Each component README has its own table of what is verified and what is not.

- **[01](projects/01-secure-cicd-pipeline/README.md) Secure CI/CD.** The Trivy gate found four fixable HIGH CVEs on its first run.
  The image is published by digest, with a keyless cosign signature and provenance.
  *Ran on:* GitHub Actions. FutIn uses the same gate structure. To test that the pipeline can move to another CI tool without losing a gate,
  a GitLab CI port ran on GitLab.com on 2026-12-22: all 6 gate jobs passed ([details](projects/01-secure-cicd-pipeline/README.md#verification-status)).
  *Not proven yet:* the port's publish-and-sign job.
- **[02](projects/02-aws-terraform-platform/README.md) AWS platform.** The keyless OIDC deploy and the plan/apply pipeline are
  applied to a real AWS account (changed for FutIn). 22 `terraform test` runs pass. Ansible roles configure a single
  server. They are tested in containers, and they ran once on AWS: a lost server was rebuilt with its data in 381 s.
  The three-zone ECS Fargate layout was applied, tested and deleted on 2026-12-20.
  *Ran on:* GitHub Actions; real AWS.
  *Not proven yet:* that layout for more than 20 minutes, or after the loss of a full zone. `host-rebuild-dev` driven
  by drpilot on AWS (its steps ran by hand). FutIn's Ansible runbook recovering more than once: it failed its first dev
  drill and passed after fixes, [one run each](projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md).
- **[03](projects/03-k8s-gitops/README.md) Kubernetes GitOps.** Argo CD sync and self-heal, and a production promotion and
  rollback with no lost request, on temporary kind clusters. `cosign verify` of the published image.
  *Ran on:* GitHub Actions. *Not proven yet:* a cluster that stays up.
- **[04](projects/04-observability-slo/README.md) Observability.** A real injected fault starts the burn-rate alert in less than
  3 minutes, and the alert reaches the pager route. A failed request is followed from log to trace. 8 rule scenarios
  pass. The SLO method runs on FutIn.
  *Ran on:* GitHub Actions; FutIn (CloudWatch). *Not proven yet:* no alarm has fired on real traffic. The logs and
  traces run in CI only, not in FutIn.
- **[05](projects/05-ai-reliability-platform/README.md) AI reliability.** The primary provider failed 100% of calls. The fallback
  still answered 100% of requests, and the circuit closed automatically. With real models on Amazon Bedrock, AWS
  refused the primary, and the fallback replaced it for 12 of 12 prompts.
  *Ran on:* GitHub Actions; Amazon Bedrock. *Not proven yet:* real traffic. Its Terraform is not applied.
- **[06](projects/06-self-service-platform/README.md) Developer platform.** The scaffold, validate and generated-tests round trip
  passes. One generated service per tier was built, scanned and run on a temporary cluster. Each policy rule has a
  mutation test. *Ran on:* GitHub Actions. *Not proven yet:* a budget, and a service that runs on it. Its Terraform
  was applied with no edits and destroyed on 2026-12-21.
- **[07](projects/07-sre-reliability-lab/README.md) SRE lab.** One SLO file makes the rules. 45 tests pass, with live chaos
  experiments. Faults held for 15 and 30 minutes send pages to Alertmanager: in 223 s (errors) and 339 s (latency),
  after one hour of normal traffic. The game-day method is used on FutIn.
  *Ran on:* GitHub Actions; the method on FutIn. On AWS on 2026-12-21, a slow `/checkout` also failed 11.8% of
  `/catalog` requests. I reproduced this on my machine: the requests never connected, and the service never saw them.
  They were lost in Docker Desktop's port forwarding, which the test client used, not in the service. The same test on a Linux runner
  without Docker Desktop lost nothing in 10 runs ([details](projects/07-sre-reliability-lab/README.md#on-aws)). *Not proven yet:* the same result on AWS, with a client that
  does not use Docker Desktop.
- **[08](projects/08-disaster-recovery-autopilot/README.md) DR autopilot.** 104 tests run against a real PostgreSQL. Three
  recovery drills have committed postmortem drafts. A full server was lost and rebuilt on containers, with its data.
  Its backup ideas run on FutIn as shell scripts, and a lost dev server was rebuilt there with and without Ansible.
  *Ran on:* GitHub Actions; FutIn. *Not proven yet:* the `drpilot` service is not deployed. No outage has affected
  users. Its drafts were [compared with FutIn's one hand-written postmortem](projects/08-disaster-recovery-autopilot/postmortems/evaluations/futin-2026-12-10.md).

The full tables (the checks that ran, what FutIn uses again, CI run counts) are in [Evidence in detail](#evidence-in-detail).

---

## About me

I am a DevOps and cloud engineer. Since 2023, I have worked as a **freelance DevOps and cloud consultant (part-time)**.
I am the **co-founder and technical lead of FutIn**, which I built and operate on AWS. Before that, I worked in tech support.

That background is the origin of this portfolio. Support work teaches you three things. Some alerts are worth a call
at night, and most are not. A runbook is more useful than a dashboard. An incident is as much about communication as
about terminal commands. These projects are the next step: the pipelines, the infrastructure and the recovery tools
that keep a support queue calm.

This repository shows clearly what has run and what is only written. I want to be hired on what I can defend.

### How this was built

I build this with Claude Code, the AI coding tool from Anthropic, under strong human control. Claude is the working
tool. The decisions, the review and the control are mine. I decide what to build and what each component must prove.
I review the changes, check the repositories, and decide what to fix or move. I run and debug the results. I keep
control of security at all times. The results in the tables come from checks that ran: in GitHub Actions, on the
real AWS server, or locally. Anything that has not run is in the "not proven" lists.

---

## Evidence in detail

This part is for technical readers. It gives the full tables behind the summaries above.

### What each component's checks cover

| Component | Checks that have run | Where |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline/README.md) Secure CI/CD | Lint, 21 unit tests, hadolint, gitleaks, image build, container smoke test, Trivy gate, SBOM, GHCR publish by digest, cosign keyless signature, provenance attestation | GitHub Actions |
| [02](projects/02-aws-terraform-platform/README.md) AWS platform | `fmt`, module wiring check, `init` + `validate` for bootstrap/dev/dev-host/prod, 22 `terraform test` runs on all three modules (mocked provider), ansible-lint and Molecule on the Ansible roles, TFLint, Checkov (21 findings triaged); the production layout applied, tested and deleted ([results](projects/02-aws-terraform-platform/docs/aws-drill.md)); the Ansible roles run once on AWS ([drill](projects/02-aws-terraform-platform/docs/dev-host-drill.md)) | GitHub Actions; real AWS |
| [03](projects/03-k8s-gitops/README.md) Kubernetes GitOps | `kustomize build`, strict kubeconform validation, policy checks on both overlays, 16 policy tests, Argo CD sync and self-heal with the real image on a kind cluster, production sync, promotion and rollback on a three-zone kind cluster, `cosign verify` of the published image | GitHub Actions |
| [04](projects/04-observability-slo/README.md) Observability | Drift check, promtool config and rule checks, 8 alert-rule scenarios, amtool, compose validation; a live stack where an injected fault fires `AvailabilityFastBurn` and the alert reaches the pager route, with the failed request followed from Loki to Tempo (CI job `stack_drill.py`; one earlier run recorded in `docs/evidence/e2e-run.md`) | GitHub Actions |
| [05](projects/05-ai-reliability-platform/README.md) AI reliability | 52 unit and end-to-end tests, image build and scan, Terraform checks; a compose-stack drill in which the primary provider's outage opens the circuit and fires the alert (the first drill ran locally and its evidence is committed) | GitHub Actions |
| [06](projects/06-self-service-platform/README.md) Developer platform | 33 tests, scaffold → validate → generated-tests round trip, generated services built, scanned and run on a kind cluster, Terraform checks | GitHub Actions |
| [07](projects/07-sre-reliability-lab/README.md) SRE lab | Lint, SLO validation, 45 tests including live chaos experiments, promtool rule checks, two 15-minute faults that fire real alerts, repeated once with an hour of history | GitHub Actions |
| [08](projects/08-disaster-recovery-autopilot/README.md) DR autopilot | Lint, playbook validation, 104 pytest tests (103 pass and 1 is skipped on GitHub's runners, which cannot bind IPv6 loopback) against a real PostgreSQL 16 server, three recovery drills with their postmortem drafts committed, and a server rebuilt with 02's Ansible roles on containers | GitHub Actions; the rebuild also by hand on AWS |

### Running live in FutIn

[FutIn](#futin-the-live-product) is a deployed product that uses these components again. The parts below run today on
the server that I created and configured. Their checks pass in the CI and deploy of that product. This is evidence for
the practices, not for the eight folders above, which do not change. FutIn's versions are changed copies in a private
repository. Its deployed environments are `dev` and production.

| Component | Used in FutIn | Not used there |
|---|---|---|
| [01](projects/01-secure-cicd-pipeline/README.md) Secure CI/CD | Same gate structure: hadolint, gitleaks, Trivy at HIGH/CRITICAL, SBOM, and a deploy job that waits for every other check. The "remove the package managers from the image" fix was used again after Trivy found 10 HIGH findings inside the bundled `npm` | cosign signing, provenance, publishing by digest |
| [02](projects/02-aws-terraform-platform/README.md) AWS platform | The VPC module (with NAT and flow logs made optional), the state bucket and OIDC provider bootstrap, the OIDC deploy role with no stored keys, TFLint and Checkov. **Applied to a real AWS account** and deployed through. Since 2026-11-28, infrastructure changes also go through a workflow that plans on every push and applies by hand, in a GitHub Environment. A port of the Ansible roles failed its first dev drill on 2026-12-21 and passed after fixes: data back and checked 7:50 after the failure, against 12:52 for FutIn's scripts on the same setup, mostly because the scripts redeploy through the whole CI pipeline ([four runs](projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)) | The ECS service module and multi-AZ layout as written here (FutIn has its own ECS stage, rehearsed once on dev and switched off), and this project's production environment |
| [03](projects/03-k8s-gitops/README.md) Kubernetes GitOps | Nothing | Everything: FutIn runs on one server with Docker Compose |
| [04](projects/04-observability-slo/README.md) Observability | The SLO method: two written objectives, an error-budget policy, request metrics by route with the PromQL to measure them, an uptime probe with an `app-down` alarm, and, since 2026-11-30, request counts sent to CloudWatch every minute with burn-rate alarms on them (six per environment, twelve in all) | The Prometheus, Alertmanager and Grafana stack (it runs in CI, where a real fault fires the alert; FutIn uses CloudWatch alarms instead). The burn-rate alarms are deployed and evaluating, but they have not fired, because real traffic is too low |
| [05](projects/05-ai-reliability-platform/README.md) AI reliability | Nothing yet. Its ECS Fargate, ALB and autoscaling Terraform is planned for FutIn at 5,000 users | Everything today |
| [06](projects/06-self-service-platform/README.md) Developer platform | Nothing yet. Its per-service environment module is planned for FutIn at 5,000 users | Everything today |
| [07](projects/07-sre-reliability-lab/README.md) SRE lab | The game-day method (hypothesis, injection, observation, verdict, follow-ups). Two game days ran on a development PC (crashes, memory runaway, spoofed addresses, load, then damaged backups and broken live data). A third drill ran on the AWS server on 2026-11-30 (stopping the API, plus a load test). On 2026-12-21 a lost dev server was rebuilt four times, with and without Ansible ([the drills](projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)). One finding is live: a CloudWatch low-CPU-credits alarm on the instance | The chaos runner and simulator code |
| [08](projects/08-disaster-recovery-autopilot/README.md) DR autopilot | The ideas, changed into shell scripts and **deployed on the instance**: a verified backup with a manifest every night at 03:15 UTC from 2026-11-12. On 2026-12-20 all 26 nights still in S3 pass, and so do production's 10 since 2026-12-11. Each nightly backup is restored into a scratch database, with checksum and row counts verified; suspect data is refused; a restore drill comes before any real restore; CI proves the refusals on every push. A drill from the S3 copy has passed on the server, and an alarm fires if no verified backup reaches S3 for 26 hours. Also runbooks per alarm, RPO/RTO, a postmortem template | The `drpilot` service as written (its logic runs as the shell scripts instead); no outage has affected users; the one postmortem covers production's launch day, and `drpilot` did not write it |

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
| 01 Secure CI/CD | 20 | 19 | 2m 09s |
| 02 AWS platform (Terraform) | 26 | 25 | 37s |
| 03 Kubernetes GitOps | 18 | 17 | 2m 37s |
| 04 Observability | 13 | 13 | 16s |
| 05 AI reliability | 23 | 22 | 1m 20s |
| 06 Developer platform | 20 | 20 | 22s |
| 07 SRE lab | 17 | 16 | 44s |
| 08 DR autopilot | 25 | 25 | 1m 13s |

Measured on 2026-12-20 from the GitHub Actions API. The table counts completed runs (passed or failed) on `main`.
Duration is from run start to last update. Typical is the median of the passing runs. Cancelled runs are not counted.
A pipeline runs only when its own folder changes. Total: 162 runs, 157 passed. The five failures:

- 05 and 07, one each, on their first run on 2026-10-26, under their earlier workflow names. 05 asked for a version of
  the Trivy action that did not exist. 07's checkout step could not run inside the Prometheus container. Earlier
  versions of this page did not show these two.
- Pipeline 01's first run on 2026-10-26: the Trivy gate found fixable HIGH findings (described in project 1).
- Pipeline 02 on 2026-11-23: its TFLint step could not download its plugin, because GitHub rate-limited the anonymous
  request. That step now authenticates.
- Pipeline 03 on 2026-11-30, the first manual `promote` run. It verified the signature and pinned the image digest.
  Then it could not open its pull request, because the repository setting that lets Actions create pull requests was
  off. With the setting on, the 2026-12-20 run opened [#141](https://github.com/Joxejaime/devops-portfolio/pull/141) by itself.

The latest run of every pipeline passes.

### Terraform on AWS

This Terraform is applied and running in FutIn's AWS account, changed for what the product needs today
([FutIn](#futin-the-live-product)).

- **From 02:** the VPC module (with NAT and flow logs made optional), the state bucket, the OIDC bootstrap and the
  keyless deploy role. Each push to `dev` deploys through them. One server takes the place of the ECS service and the
  multi-AZ layout until the [written scale-up conditions](showcase/capacity-and-cost.md#when-i-will-move-to-ecs-and-rds)
  are met. That next stage (ECS Fargate, load balancer and RDS) is built in FutIn. It was rehearsed once on dev and is
  switched off.
- **From 08:** the restore-and-verify backups, the S3 copy and its alarm, and the restore drill. They run on the server
  as shell scripts.
- **Next:** the Terraform of 05 and 06, planned for FutIn at 5,000 users.

### Not proven anywhere yet in these eight components

An Argo CD sync on a cluster that stays up. Dev sync and self-heal, and a production promotion and rollback, run in CI
on temporary kind clusters only.

What is proven here: 03's manual `promote` job runs end to end. On 2026-12-20 it verified the signature, pinned the
digest and opened its own pull request, [#141](https://github.com/Joxejaime/devops-portfolio/pull/141). That pull
request merged the same day after its checks passed. Signing is proven (the `publish` job of 01 passes on `main`).
Verification is proven too: 03's `verify-published-image` job runs `cosign verify` against the newest image that 01
published on `main`.

[`projects/00-start-here/docs/PORTFOLIO-GUIDE.md`](projects/00-start-here/docs/PORTFOLIO-GUIDE.md) is the plan to turn
each of these gaps into evidence.

[`ENGINEERING-NOTES.md`](projects/00-start-here/docs/ENGINEERING-NOTES.md) describes three problems from this work
where the reasoning was more important than the patch: a Docker layer model that was wrong, a lint rule worth
suppressing on purpose, and a hardening change that Dependabot almost reverted twice.

---

## Repository layout

The eight folders under `projects/` are the engineering record. There is one folder for each stage of
[a single delivery lifecycle](projects/00-start-here/README.md#one-lifecycle), and each folder has its own tests and pipeline.
`showcase/` is the reading view. It groups the folders into the three projects above, plus the FutIn page.

```
devops-portfolio/
├── showcase/                           FutIn and the three projects, as a reader meets them
├── projects/
│   ├── 00-start-here/                  detailed index, end-to-end diagram, evidence plan
│   ├── 01-secure-cicd-pipeline/        release-tracker service, Dockerfile, scan, SBOM, signing
│   ├── 02-aws-terraform-platform/      Terraform modules, dev/prod, OIDC, Ansible recovery roles
│   ├── 03-k8s-gitops/                  Kustomize overlays, Argo CD apps, policy checker
│   ├── 04-observability-slo/           burn-rate rules, Alertmanager, Grafana, Loki, Tempo, runbooks
│   ├── 05-ai-reliability-platform/     gateway, resilience patterns, k8s, terraform, drill report
│   ├── 06-self-service-platform/       platformctl, policies, terraform module, catalog
│   ├── 07-sre-reliability-lab/         slogen, chaos runner, demo service, game days
│   └── 08-disaster-recovery-autopilot/ drpilot, playbooks, data checks, postmortem drafts
├── .github/workflows/                  one workflow per component, path-filtered to its folder
└── scripts/                            diagram rendering, offline verification, living scorecard
```

GitHub runs workflows only from the repository root. Thus each pipeline is in
`.github/workflows/0N-<component>.yml`, with a `paths:` filter and that folder as its working directory.

### Branches

| Branch | Role |
|---|---|
| `main` | The only long-lived branch. It is always ready to release. Images are published and signed from `main` only. |
| work branches | Short-lived, one for each change. Tests, linting, security scans and integration checks run on every push and pull request. Dependabot opens its update PRs against `main`. |

Flow: work branch → pull request into `main` → checks pass → merge. There is no `staging` branch here.
A ruleset on `main` enforces this flow: a pull request and a passing check, with no force push or deletion.
In this repository, the Terraform apply is a manual workflow run that a reviewer must approve, because nothing here
must stay running. Automatic deployment to AWS runs in [FutIn](#futin-the-live-product). There, each push to `dev`
is built, scanned and deployed over OIDC and SSM after all checks pass.

Run every offline check for all projects:

```bash
./scripts/verify.sh
```

## Diagrams

The diagrams are plain SVG files, so GitHub shows them with no extra tools. Each colour shows a role (client,
service, protection, observability, alert, success, cloud). Each diagram has a legend and a short "in plain words"
explanation. The current SVGs were drawn separately from the Mermaid sources. The `.mmd` files next to them are a
simpler outline of each diagram. `scripts/build_schematics.py` would replace the SVGs with the older Mermaid look, so
it does not run unless you add `--overwrite-svgs`.

## License

MIT. See [`LICENSE`](LICENSE) at the root and the `LICENSE` of each component.

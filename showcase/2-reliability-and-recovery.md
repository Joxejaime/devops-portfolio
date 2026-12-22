# 2 · Reliability and recovery

*Reading order: [FutIn](4-fut-in.md) → [1 · Delivery platform](1-delivery-platform.md) → **2 · Reliability and recovery** → [3 · Developer platform](3-developer-platform.md) · [Portfolio home](../README.md)*

**Three answers to the same question: what happens when it breaks?** A gateway that keeps serving while a
provider is down, a lab that states reliability as numbers and rehearses failure against them, and an
autopilot that drives the recovery and writes the postmortem draft with the timeline it actually observed.

Built from [05](../projects/05-ai-reliability-platform/README.md) · [07](../projects/07-sre-reliability-lab/README.md) ·
[08](../projects/08-disaster-recovery-autopilot/README.md)

![What happens when it breaks: stay up, prove it, recover](schematics/2-reliability-and-recovery.svg)

## Stay up · [05 AI reliability platform](../projects/05-ai-reliability-platform/README.md)

An AI-backed service built so the chat endpoint is the least interesting part. Retries use full jitter and
deadlines; each provider sits behind its own circuit breaker with a half-open probe; a fallback provider takes
over when the primary opens; per-tenant rate limits and budget caps stop one noisy tenant from spending
everyone's capacity, and a cache absorbs repeats.

**Measured:** in a simulated total outage of the primary, all 180 requests still succeeded through the
fallback and the circuit closed again by itself on recovery. Failing over costs latency — about 290 ms at the
median against about 140 ms healthy — and that trade is the point: a slower answer beats no answer. It is a
single local run demonstrating behaviour, not a capacity benchmark, and the providers are mocks. A short
[drill with real models](../projects/05-ai-reliability-platform/docs/live-drill.md) on Amazon Bedrock showed the same failover.

## Prove it · [07 SRE reliability lab](../projects/07-sre-reliability-lab/README.md)

One SLO file is the source of truth for the Prometheus recording rules, the burn-rate thresholds and the
error-budget maths. A simulator replays incidents through those alert policies, and a chaos runner injects
faults against a live demo service and writes a game-day report.

**Measured:** a 5% error rate held for 30 minutes pages after 18 minutes, having already spent 2.2% of the
monthly budget. The delay is the price of the one-hour window and is worth defending rather than hiding — it
is what stops a blip from waking someone. Both game-day hypotheses held on localhost. Against a server on AWS (2026-12-21) the latency one failed: a slow `/checkout`
also failed 11.8% of `/catalog` requests. A code audit fixed two timing bugs in the runner and made the report name each
failure. With that, the failures were reproduced on my machine: the requests never connected and the service never saw
them. They were lost in Docker Desktop's port forwarding, which the test client used, not in the service. On a Linux runner
without Docker Desktop, the same test lost nothing in 10 runs. This is not yet
confirmed on AWS. The reports also record flaws found
in the chaos runner itself, including an untested blast-radius claim and a "recovery time" that was really
just the window length.

## Recover · [08 Disaster recovery autopilot](../projects/08-disaster-recovery-autopilot/README.md)

`drpilot` takes alerts from the monitoring in project 04, opens an incident, runs the matching recovery
playbook, and only calls a service recovered after consecutive healthy probes **and** passing data checks.
When the incident closes it writes a postmortem draft with the timeline, every step and its output, and
whether the declared RTO and RPO were met.

It deliberately refuses to guess. Root cause, plain-language impact and action-item owners are left as
explicit `TODO (human)` sections, because an automated postmortem that invents a root cause is confident
fiction.

**Measured:** 104 tests (103 pass, 1 skipped on GitHub's runners, which cannot bind IPv6 loopback) against a real PostgreSQL 16 server, and three disaster-recovery drills whose
postmortem drafts are committed — a clean restore, a poisoned backup that was skipped, and a rotted backup
that was refused and escalated rather than restored. A fourth drill loses [the whole server](../projects/08-disaster-recovery-autopilot/README.md#losing-the-whole-server):
02's Ansible roles rebuild it and the data comes back from a snapshot, on containers in CI, and once by hand on AWS
([381 s](../projects/02-aws-terraform-platform/docs/dev-host-drill.md)).

## Proven

All three workflows run on GitHub and pass: 52 tests, an image build and HIGH/CRITICAL scan, and a compose-stack
provider-outage drill for 05; 45 tests including live chaos experiments against the running demo service, plus
`promtool check rules`, for 07; and lint, playbook validation and the 104-test real-PostgreSQL suite for 08 (103 pass, 1
skipped in CI). CI also runs 08's three recovery drills end to end on every change and keeps their postmortem drafts as
build artifacts. In 05's CI drill the primary provider fails every call, all requests are still answered through the
fallback, `PrimaryProviderCircuitOpen` fires 65 s after the fault and resolves after recovery. The 180-request run quoted
above was the first, local run, and its evidence is committed.

**On AWS:** 08 runs in [FutIn](../README.md#futin-the-live-product)'s AWS account, adjusted to one server per environment: the restore-and-verify backups run as shell
scripts every night, upload to S3 and raise a CloudWatch alarm if no verified backup arrives for 26 hours, and a
restore drill from the S3 copy has passed on the server. Read on 2026-12-20: all 26 nightly backups still in S3 are verified on dev (2026-11-19 to 2026-12-14, when dev was set to pause; kept 30 days) and 10 of 10 on production (2026-12-11 to 2026-12-20), none missing. The same drill, run by hand on production on 2026-12-14, matched exact row counts for 19 tables, with a 2 s restore. 05's Terraform (ECS Fargate, ALB, autoscaling) is planned for FutIn once it reaches 5,000 users.

## Not proven

Rebuilding a server with Ansible has passed once on a real product, on dev only. FutIn lost its dev server four times on 2026-12-21,
with and without Ansible, before and after fixes ([the drills](../projects/02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)). Its copy of the
roles first skipped the restore on seeded demo data and still reported success. After fixes it had the data back and checked 7:50
after the failure, with no manual fix, against 12:52 for FutIn's scripts on the same setup. Most of that gap is the scripts
redeploying through the whole CI pipeline, not Ansible, and each figure is one run. drpilot has not driven a rebuild on AWS. CI syntax-checks 08's alert rules with `promtool check rules`, which proves they parse, not that they fire correctly. 07's
rules do fire: since 2026-12-20 CI holds each fault for 15 minutes, and the pages reached Alertmanager after 159 s (errors) and
138 s (latency) with two minutes of history, and after 223 s and 339 s with an hour of it. The pager is a placeholder.

---

Next: [3 · Developer platform](3-developer-platform.md) · [All pages](README.md)

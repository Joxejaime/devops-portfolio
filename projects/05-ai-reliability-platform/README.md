# AI Reliability Platform

A resilient **LLM gateway** built as an end-to-end engineering lifecycle exercise: the application,
the infrastructure it runs on, the delivery pipeline, observability with SLO-based alerting,
incident runbooks, and a failure drill with recorded results.

The point is not the chat endpoint (the providers are mocks unless you set a Bedrock model). The point is everything that makes an
AI-backed service *operable*: it keeps answering when a provider fails, it protects itself and its
budget from noisy tenants, and it tells you honestly how it is doing.

```mermaid
flowchart LR
    C[Client] --> G[Gateway<br/>rate limit, budget, cache]
    G --> P[Primary provider]
    G -. circuit open / failure .-> F[Fallback provider]
    G --> M[(/metrics)] --> PR[Prometheus<br/>SLO rules + alerts] --> GR[Grafana]
```

![An AI gateway that keeps answering when a provider fails](docs/schematics/01-architecture.svg)

<sub>Source: [`01-architecture.mmd`](docs/schematics/01-architecture.mmd) · [all schematics](docs/schematics/README.md)</sub>

![The six paths a request can take](docs/schematics/02-request-flow.svg)

<sub>Source: [`02-request-flow.mmd`](docs/schematics/02-request-flow.mmd) · [all schematics](docs/schematics/README.md)</sub>

Also drawn: [circuit breaker](docs/schematics/03-circuit-breaker.svg), [AWS deployment](docs/schematics/04-aws-deployment.svg) (not applied) and
[delivery pipeline](docs/schematics/05-delivery-pipeline.svg).

## What it demonstrates

| Area | Where |
|---|---|
| Real models behind the same contract: Amazon Bedrock, with requests signed by the standard library | `gateway/bedrock.py`, `scripts/live_drill.py` |
| Resilience patterns: retries with full jitter and deadlines, circuit breaker with half-open probe, fallback, graceful degradation | `gateway/resilience.py`, `gateway/router.py` |
| Cost and abuse protection: per-tenant rate limits and token budgets, bounded memory | `gateway/limits.py` |
| Observability: Prometheus metrics, JSON logs, request IDs, Grafana dashboard | `gateway/metrics.py`, `observability/` |
| SLOs and multi-window burn-rate alerting (Google SRE Workbook style) | `observability/rules/slo.yml`, `docs/slo.md` |
| Testing failure paths deterministically (fake clocks, scripted providers) plus real-server E2E tests | `tests/` |
| Containers and Kubernetes hardening: non-root, read-only FS, probes, HPA, PDB, NetworkPolicy | `Dockerfile`, `k8s/` |
| Infrastructure as code on AWS: ECS Fargate, ALB, private subnets, autoscaling, CloudWatch alarms | `terraform/` |
| CI/CD: lint, tests, config validation, image + IaC scanning, provenance and SBOM on release | `.github/workflows/05-ai-reliability-platform.yml` (repository root) |
| Incident response: runbooks, postmortem template, failure drill with measured results | `docs/runbooks/`, `docs/incident-drill-report.md` |

## Quick start

Requires Python 3.11+ (no third-party packages) and, for the full stack, Docker.

```bash
make test        # 52 tests, about 4 seconds
make run         # gateway on :8080 with admin routes enabled (lab token)

curl -s localhost:8080/v1/chat -H 'X-Tenant: demo' -H 'Content-Type: application/json' \
     -d '{"prompt": "Summarise our incident process", "max_tokens": 64}'

make up          # gateway + Prometheus (:9090) + Grafana (:3000, admin/admin)
make drill       # inject a primary outage, watch the circuit open and traffic fail over
```

### Break it on purpose
```bash
curl -s -X POST localhost:8080/admin/faults -H 'X-Admin-Token: lab-only-token' \
     -H 'Content-Type: application/json' -d '{"provider": "primary", "error_rate": 1.0}'
curl -s localhost:8080/admin/state -H 'X-Admin-Token: lab-only-token'   # circuit goes "open"
```

## Evidence

[`docs/incident-drill-report.md`](docs/incident-drill-report.md): in a simulated total outage of the primary
provider, all 180 requests still succeeded through the fallback (p50 about 290 ms vs about 140 ms healthy), the
circuit opened, and it closed again automatically after recovery. It is a local, single-run
demonstration of behaviour, not a capacity benchmark.

[`docs/live-drill.md`](docs/live-drill.md): the same gateway in front of real models on Amazon Bedrock, on 2026-12-20. Amazon Nova 2 Lite
answered 12 of 12 prompts as the primary. Then I set the primary to Claude Haiku 4.5, which AWS refused: the circuit opened after
3 refusals, skipped the primary 9 times, and Nova Micro answered all 12.

The first attempt had Claude as the healthy primary and failed its check. AWS refuses Claude until the account owner submits Anthropic's use-case form,
and the gateway hid that well: every request was still answered, by the fallback. Only the open circuit showed the problem, which is why
an open primary circuit has its own alert.

To use real models, set `GATEWAY_PRIMARY_MODEL`, `GATEWAY_FALLBACK_MODEL` and `GATEWAY_BEDROCK_REGION`, and raise
`GATEWAY_ATTEMPT_TIMEOUT` and `GATEWAY_REQUEST_TIMEOUT` (the drill uses 10 s and 25 s; the defaults suit the mocks).

## What has and has not been verified

| Verified (run in the build environment) | Not verified (written carefully, needs a run) |
|---|---|
| All 52 unit and end-to-end tests pass | `terraform apply`: Terraform runs on AWS through FutIn (02's modules, adjusted to one server); this ECS Fargate stack is the next step, planned for FutIn once it reaches 5,000 users (CI runs `fmt`, `init -backend=false` and `validate`, which check syntax and provider schemas, not real behaviour) |
| Live gateway driven through the incident drill; the image is built and scanned for HIGH/CRITICAL on every CI run | Kubernetes manifests applied to a cluster |
| Rule files, dashboard JSON and k8s hardening checks (`scripts/validate_configs.py`) | Real traffic from real users; Claude answering through the gateway (AWS refuses it until the use-case form is submitted) |
| **Run on GitHub (CI job "Compose stack, dashboard and a provider-outage drill", `scripts/stack_drill.py`):** the compose stack starts; Prometheus scrapes the gateway; all 10 dashboard panels' queries run through Grafana; with the primary provider failing 100% of calls, 100% of requests were still answered through the fallback, `PrimaryProviderCircuitOpen` fired 65 s after the fault and the dashboard showed the circuit open; after the fault was cleared the circuit closed and the alert resolved | The `availability` and `fallback share` panels returned no value in the quiet baseline (no errors yet), so they are checked for errors only |

## Limitations and next steps
Single-process state (rate limits and cache are per instance), authentication is opt-in (`GATEWAY_API_KEYS`; unset, `X-Tenant` is trusted),
real models tried with 24 prompts only, and one failure mode drilled. See [`docs/architecture.md`](docs/architecture.md) and
[`docs/security.md`](docs/security.md) for the full trade-off and gap lists.

## Repository layout
```
gateway/          application (stdlib only)        tests/         unit + e2e tests
observability/    Prometheus rules, Grafana        k8s/           Kubernetes manifests
terraform/        AWS ECS Fargate                  docs/          architecture, SLOs, runbooks, drill report
loadtest/         load generator                   scripts/       incident drill, config validation
```

## License
MIT

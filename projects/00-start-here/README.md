# Start here

This repository holds **eight components**, grouped into three projects. This folder is the engineer's map:
what each component is, what order to read them in, and what each one actually proves. The components are
siblings of this folder.

> Looking for the reading view rather than the parts list? [`showcase/`](../../showcase/README.md) presents the same
> work as the three projects a reviewer meets first.

## Pick a path

**Short on time (10 minutes).** Read project [01](../01-secure-cicd-pipeline/README.md) for delivery and
[04](../04-observability-slo/README.md) for operations. Between them they show the two halves of the job.

**Reviewing for a role.** Follow the order below. It is the order of the lifecycle: 01 to 04 build and run a service, 05 to 08 keep it running and make the next one easier.

**Looking for depth in one area.** Jump straight to the project that matches: resilience patterns in
[05](../05-ai-reliability-platform/README.md), platform engineering in [06](../06-self-service-platform/README.md),
SLO practice in [07](../07-sre-reliability-lab/README.md), automated disaster recovery and postmortems in
[08](../08-disaster-recovery-autopilot/README.md).

## One lifecycle

![Start, build, provision, release, observe, stay up, rehearse, recover](docs/schematics/01-lifecycle.svg)

<sub>Source: [`01-lifecycle.mmd`](docs/schematics/01-lifecycle.mmd)</sub>

The eight components are the stages of one software delivery lifecycle. This is what each one hands to the next, and what is
only shared practice so far.

| Stage | Component | What it takes from the others | In FutIn |
|---|---|---|---|
| 1 Start | 06 | The rules the other stages need (pinned actions, probes, SLOs), as a template and a policy check | Planned |
| 2 Build | 01 | | Yes, same gates; no signing |
| 3 Provision | 02 | Runs 01's image on Fargate, or on one server that its Ansible roles configure | Yes, on one server per environment, with its own scripts. A port of the Ansible roles failed its first dev drill and [passed after fixes](../02-aws-terraform-platform/docs/futin-drill-2026-12-21.md) |
| 4 Release | 03 | Verifies 01's signature and promotes that digest | No: it deploys with Docker Compose |
| 5 Observe | 04 | Watches 01's `release-tracker` | Yes, the SLO method, in CloudWatch |
| 6 Stay up | 05 | Shared practice only: its own service | Planned |
| 7 Rehearse | 07 | The SLO method of 04, on its own demo service | Yes, the game-day method |
| 8 Recover | 08 | 04's alerts, 02's Terraform and Ansible, 01's image at 03's digest | Yes, backups and restores as shell scripts; a lost dev server rebuilt with and without Ansible |

"Yes" means an adapted version runs in the private product. [The detailed list](../../README.md#running-live-in-futin) says what is and is not used there.

## Projects 01 to 04: one service, end to end

Four connected projects that follow **one service** from commit to on-call: build and ship it securely,
provision the platform, deploy it with GitOps, then observe it against SLOs.

![End-to-end view of projects 01 to 04](docs/schematics/00-end-to-end.svg)

<sub>Source: [`00-end-to-end.mmd`](docs/schematics/00-end-to-end.mmd) · [all schematics](docs/schematics/README.md)</sub>

| # | Project | Skills shown |
|---|---|---|
| 01 | [Secure CI/CD pipeline](../01-secure-cicd-pipeline/README.md) | GitHub Actions, Docker hardening, Trivy, SBOM, cosign, provenance |
| 02 | [AWS platform with Terraform](../02-aws-terraform-platform/README.md) | IaC modules, VPC, ECS Fargate, ALB, autoscaling, OIDC, remote state, Ansible roles tested with Molecule |
| 03 | [Kubernetes and GitOps](../03-k8s-gitops/README.md) | Kustomize, Argo CD, Pod Security, NetworkPolicy, HPA/PDB, policy-as-code |
| 04 | [Observability and SLOs](../04-observability-slo/README.md) | Prometheus, Alertmanager, Grafana, burn-rate alerts, logs and traces (OpenTelemetry Collector, Loki, Tempo), runbooks, game day |

These four share one small service (`release-tracker`, built in project 01). Projects 02 to 04 use its image
or its `/metrics` endpoint, so unlike the rest of the repository they are meant to be read together.

## Projects 05 to 08: keeping it running

The second half of the lifecycle. 08 works directly on 01 to 04. 05, 06 and 07 go deeper into one stage each, with their own service.

| # | Project | Skills shown |
|---|---|---|
| 05 | [AI reliability platform](../05-ai-reliability-platform/README.md) | Retries with jitter, circuit breaker, fallback, rate limits and budgets, measured outage drill |
| 06 | [Self-service platform](../06-self-service-platform/README.md) | Service scaffolding, policy-as-code with rule IDs, service catalog, Terraform environments |
| 07 | [SRE reliability lab](../07-sre-reliability-lab/README.md) | SLOs as code, generated burn-rate alerts, incident simulator, chaos experiments, game days |
| 08 | [Disaster recovery autopilot](../08-disaster-recovery-autopilot/README.md) | Alert-driven recovery playbooks, PostgreSQL restores proven in a scratch database, data validation, RTO/RPO checks, automatic postmortem drafts, DR drills; rebuilds a lost server from 01, 02, 03 and 04 |

Projects 01 and 04 overlap in topic with 05 and 07, but run separately. 01 and 04 are the more recent and more
carefully verified; 05 and 07 go further into resilience patterns and chaos practice.

## Be precise about what is proven

Each project README has a table separating what was actually run from what was not.

The CI workflows for all eight components run on GitHub and their latest runs pass. Between them they cover lint and tests for every project, the
image build with a Trivy gate and an SBOM, GHCR publish with a keyless cosign signature and provenance,
`terraform validate` with TFLint and Checkov, kubeconform and policy checks on rendered manifests, and promtool
rule unit tests. Project 04's end-to-end alert run and project 05's provider-outage drill first ran locally (recorded in
their evidence files) and now run in CI on a Compose stack: a real injected fault fires the alert, and in 04 it reaches the
pager route.

**Applied on AWS:** 02's Terraform (VPC module, state and OIDC bootstrap, keyless deploy role), 08's backup and
restore practices and 04's SLO method (request counts and twelve burn-rate alarms in CloudWatch, six per environment) run in
[FutIn](../../README.md#futin-the-live-product)'s AWS account, adjusted to what the product needs today.
On 2026-11-30 an outage drill and a read load test also ran on that server, and on 2026-12-21 its dev server was lost and
rebuilt four times, with and without Ansible ([the drills](../02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)). 05's and 06's
Terraform is planned for FutIn once it reaches 5,000 users.

**Run on AWS and then deleted** (my own runs, outside FutIn's environments): 02's three-zone ECS layout (2026-12-20) and its
single-server Ansible drill (2026-12-21), 05's gateway in front of real models on Amazon Bedrock (2026-12-20), 06's generated
Terraform applied unedited (2026-12-21), and 07's chaos experiments against a server on AWS (2026-12-21).

**Still unproven anywhere:** an Argo CD sync on a persistent cluster (CI syncs dev, and promotes and rolls back production, on throwaway kind clusters),
while 03's manual `promote` job ran end to end on 2026-12-20 and opened its own pull request ([#141](https://github.com/Joxejaime/devops-portfolio/pull/141)).
Anything marked "Not run" in a project table has not been executed.

Run every offline check, from the repository root:

```bash
./scripts/verify.sh
```

[`docs/ENGINEERING-NOTES.md`](docs/ENGINEERING-NOTES.md) covers three problems from building this that
needed an explanation rather than a patch: why deleting a file from a Docker image does not remove it, a lint
rule that is right in general and wrong here, and how Dependabot can quietly undo a hardening pass.

See [`docs/PORTFOLIO-GUIDE.md`](docs/PORTFOLIO-GUIDE.md) for turning this into evidence: screenshots to
capture, resume bullet templates, interview talk tracks, and honest limitations worth volunteering.

# 1 · Delivery platform

*Reading order: [FutIn](4-fut-in.md) → **1 · Delivery platform** → [2 · Reliability and recovery](2-reliability-and-recovery.md) → [3 · Developer platform](3-developer-platform.md) · [Portfolio home](../README.md)*

**One service, `release-tracker`, followed from a commit to an on-call page.** It is built and signed by a
pipeline that refuses to ship a vulnerable image. It is designed for a multi-AZ AWS platform deployed without stored
cloud keys (the Terraform and OIDC deploy role are applied and running on AWS in [FutIn](../README.md#futin-the-live-product)), reaches clusters only through reviewed pull requests, and is watched against
error-budget SLOs.

Built from [01](../projects/01-secure-cicd-pipeline/README.md) · [02](../projects/02-aws-terraform-platform/README.md) ·
[03](../projects/03-k8s-gitops/README.md) · [04](../projects/04-observability-slo/README.md)

![From a commit to an on-call page](schematics/1-delivery-platform.svg)

## Proven

All four workflows run on GitHub and pass.

- **01** — lint, tests, hadolint, gitleaks, image build, container smoke test, Trivy gate, SBOM, GHCR publish by digest, cosign keyless signature, provenance attestation
- **02** — `fmt`, module wiring check, `init` and `validate` for bootstrap, dev, dev-host and prod, 22 `terraform test` runs on all three modules (mocked provider), ansible-lint and Molecule on the Ansible roles, TFLint, Checkov with its first 21 findings triaged and each skip justified in the code
- **02 on AWS** — applied and running in [FutIn](../README.md#futin-the-live-product)'s AWS account, adjusted to what it needs today: the VPC module, the
  state and OIDC bootstrap and the keyless deploy role, with every push to its `dev` branch deployed through them.
  One server takes the place of the ECS service and multi-AZ layout until its scale-up conditions are met
- **02, production layout** — applied to a real AWS account on 2026-12-20, tested and deleted: three zones, HTTPS, a rollout, an automatic
  rollback and a replaced task, with all 909 requests answered ([results](../projects/02-aws-terraform-platform/docs/aws-drill.md))
- **03** — `kustomize build`, strict kubeconform validation, policy checks on both overlays, 16 policy tests, an Argo CD sync and self-heal with the published image on a throwaway kind cluster, a production sync, promotion and `git revert` rollback on a second one (all 579 requests sent meanwhile were answered), and `cosign verify` of the image 01 published
- **04** — generated-file drift check, promtool config and rule checks, 8 alert-rule scenarios, amtool, and a live Compose stack where injected errors fire `AvailabilityFastBurn` (after 160 s on 2026-12-20) and the alert reaches the pager route in the webhook sink; a failed request is then followed from its log line in Loki to its trace in Tempo

## Not proven

Argo CD has synced dev and production only on throwaway kind clusters in CI, never on a persistent cluster. A real
burn-rate alert fires only on the Compose stack in CI; on FutIn twelve burn-rate alarms (six on dev, six on production) are deployed and none has fired.
03's manual `promote` job failed at its last step on its first run, because of a repository setting. On 2026-12-20 it ran end to
end and opened its own pull request, [#141](https://github.com/Joxejaime/devops-portfolio/pull/141), which was merged after its checks passed.
[The portfolio guide](../projects/00-start-here/docs/PORTFOLIO-GUIDE.md) is the plan for converting each of
those into evidence.

## What the pipeline caught

The Trivy gate failed its first real run on four fixable HIGH CVEs living inside `pip` and its bundled wheel in
the base image. Deleting the packages in a later layer was not enough — the scanner still read them from the
base layer. The final stage is now `FROM scratch` with the cleaned filesystem copied in, so the image that gets
scanned is exactly the image that runs. The gate stayed strict throughout.

A second failure was infrastructure, not security: the vulnerability database download rate-limited and the
step died with no explanation, because its stderr was discarded. It now retries, falls back to a second
mirror, and prints the real error.

A third came from the GitOps side: with the image pinned by digest, the pod never became Ready on the kind cluster,
because `kind load` stores an image without its registry digest name. The job now pulls the digest on the node itself.

## The four stages

| Stage | What it does | Decisions worth asking about |
|---|---|---|
| **Ship** · [01](../projects/01-secure-cicd-pipeline/README.md) | Lint, 21 unit tests, Dockerfile lint and secret scan on every pull request; image built and smoke-tested; Trivy fails the build on fixable HIGH or CRITICAL findings; SBOM per build; on `main` the image is published by digest, signed keylessly with cosign and given a provenance attestation | Why fail only on *fixable* findings; why sign the digest rather than the tag; least-privilege `permissions:` per job |
| **Run** · [02](../projects/02-aws-terraform-platform/README.md) | Terraform modules for a multi-AZ VPC and ECS Fargate behind an ALB, separate dev and prod, remote state with locking, plan on pull request and apply behind an environment approval using GitHub OIDC | One shared NAT gateway in dev against one per AZ in prod; OIDC instead of access keys; why the task role starts with no permissions |
| **Deploy** · [03](../projects/03-k8s-gitops/README.md) | Kustomize base with dev and prod overlays, Argo CD auto-syncing dev and waiting for a human on prod, Pod Security `restricted`, default-deny networking, and a policy checker with tests that prove it rejects bad manifests | Why dev self-heals but prod waits; rollback as a reverted pull request; mutation tests on every policy rule |
| **Observe** · [04](../projects/04-observability-slo/README.md) | Multi-window burn-rate alerts at 14.4x, 6x, 3x and 1x generated from one SLO file, Alertmanager routing and inhibition, dashboards as code, logs linked to traces, runbooks, a postmortem template and a game-day plan | Why two windows per alert; what inhibition prevents; why a runbook link rides on every page |

---

Next: [2 · Reliability and recovery](2-reliability-and-recovery.md) · [All pages](README.md)

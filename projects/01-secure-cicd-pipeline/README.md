# 01 · Secure CI/CD pipeline for a containerised service

A small HTTP service (`release-tracker`) taken through a pipeline that lints, tests, builds, scans,
generates an SBOM, publishes to GHCR, signs the image and attests its provenance. The point is not the
app; it is a delivery path where every step is automated and a bad change cannot reach `main`
unnoticed.

![Pipeline stages and gates](docs/schematics/01a-cicd-pipeline.svg)

<sub>Source: [`01a-cicd-pipeline.mmd`](docs/schematics/01a-cicd-pipeline.mmd) · [all schematics](docs/schematics/README.md)</sub>


![Container lifecycle: probes, metrics, graceful shutdown](docs/schematics/01b-container-lifecycle.svg)

<sub>Source: [`01b-container-lifecycle.mmd`](docs/schematics/01b-container-lifecycle.mmd) · [all schematics](docs/schematics/README.md)</sub>


## What it demonstrates
- **Pipeline as code** (`.github/workflows/01-secure-cicd.yml`): least-privilege `permissions` per job,
  concurrency control, timeouts, build cache, jobs gated by `needs`.
- **Shift-left security:** secret scanning, image vulnerability scanning with SARIF upload to the
  Security tab, SBOM (SPDX), keyless signing with Sigstore, SLSA-style provenance.
- **Hardened container:** non-root fixed UID, no shell login, healthcheck, and a design that needs no
  writable filesystem (no bytecode, no temp files) so it is meant to run with a read-only root and
  `--cap-drop ALL` (the `make run` target does exactly that). Since 2026-12-20 the CI smoke test runs it with the same flags and checks inside
  the container that the root is read-only, no capabilities are left and `no-new-privileges` is set.
- **Operable service:** liveness/readiness endpoints, Prometheus metrics, structured JSON logs with
  request IDs, graceful shutdown (readiness flips to 503 on SIGTERM so load balancers drain first).
- **Tracing, off by default:** with `OTEL_EXPORTER_OTLP_ENDPOINT` set, the service continues the caller's W3C trace and exports
  spans over OTLP from a background thread. If the collector is down, requests are not affected and spans are dropped.
  Project 04 turns it on and checks it.
- **Supply-chain hygiene:** Dependabot for Actions and Docker.

## Run it locally
```bash
cd app && python3 -m unittest discover -s tests -v     # 21 tests
cd .. && make build run                                 # needs Docker
curl -s localhost:8080/healthz
curl -s -XPOST localhost:8080/api/deployments \
  -d '{"service":"billing","version":"1.4.2","environment":"prod"}'
curl -s localhost:8080/metrics | head
```
API: `GET /healthz`, `GET /readyz`, `GET /metrics`, `GET|POST /api/deployments`.
`ENABLE_CHAOS=true` adds `/api/simulate?status=500&delay_ms=300` for failure drills (used in project 04).

## Design decisions
| Decision | Why |
|---|---|
| Standard library only | No dependency CVEs to chase; the image has two files of app code. A real service would use a framework and the OpenTelemetry SDK: the pipeline is identical. |
| Scan fails the build on HIGH/CRITICAL with fix available (`ignore-unfixed`) | Blocks actionable risk without making the pipeline unusable over unfixable base-image findings. |
| Sign and attest by **digest**, not tag | Tags are mutable; a digest identifies exactly what was built. |
| `workflow_run`-free, single workflow | Easier to read and review than chained workflows. |
| Actions pinned to commit SHAs | A tag can be moved to different code, a SHA cannot; the version stays in a comment and Dependabot keeps both current. |

## Verification status
| Check | Status |
|---|---|
| 21 unit tests, ruff lint | Run in the build environment: pass |
| Live process test: health, create/list, metrics, fault injection, SIGTERM graceful shutdown | Run: pass |
| hadolint, actionlint on the workflow | Run: clean |
| GitHub Actions on the pull request: lint and test, hadolint, gitleaks, `docker build`, container smoke test (`/healthz`, `/metrics`), Trivy HIGH/CRITICAL gate, SBOM artifact | **Run on GitHub: pass.** Trivy first failed the build on fixable HIGH CVEs (see below); the fix is in the Dockerfile. |
| GHCR push by digest, cosign keyless signing, build provenance attestation (`publish` job on `main`) | **Run on GitHub: pass.** The first attempt failed at signing: `github.repository_owner` keeps its capitals, and registry references must be lowercase, so cosign could not parse the image reference. The image name is now lowercased in the job. 03's CI verifies the published image with `cosign verify`. |
| GitLab CI port ([`.gitlab-ci.yml`](.gitlab-ci.yml)): the same gates as GitLab jobs. The scan and SBOM jobs read a saved image, and the scan feeds GitLab's container-scanning report. Signing uses GitLab's own OIDC token | **Ran on GitLab.com on 2026-12-22, on GitLab's shared runners ([pipeline #3231800980](https://gitlab.com/Joxejaime/devops-portfolio/-/pipelines/3231800980)).** All 6 gate jobs passed: 21 tests pass, hadolint clean, gitleaks scanned 221 commits with no leaks, the build in Docker-in-Docker (`docker:29.1.3-dind`) and its smoke test confirmed a read-only root with no capabilities and no new privileges, Trivy found 0 HIGH/CRITICAL and uploaded GitLab's container-scanning report, Syft wrote an SPDX 2.3 SBOM of 89 packages. Before that, on 2026-12-21, I ran each job's script on my machine in its own pinned image. That run found two problems: gitleaks flagged a placeholder token in old history, which the GitHub job did not scan then (now in [`.gitleaksignore`](../../.gitleaksignore); since 2026-12-22 the GitHub job also scans the full history), and Syft's plain image has no shell, so GitLab could not run it (now its `-debug` image). *Not proven:* the publish-and-sign job, which runs only on the default branch and needs a GitLab registry and its OIDC token. The GitLab project is an imported copy that does not follow GitHub by itself. The lifecycle still runs through the GitHub job: its signed image is the one 03 promotes, 04 watches and 08 restores, and FutIn uses the GitHub version. I built the port to test portability: whether this pipeline can move to another CI tool without losing any of its gates. Nothing downstream consumes it. |
| Running live in a real product (FutIn, private repository) | **Run on GitHub and in a live AWS deployment: pass.** An adapted copy of this pipeline gates every release of FutIn: the same order (hadolint, gitleaks, Trivy, SBOM, then a deploy job that waits for all of them) passes on every push to `dev`, and its deploy job has put the image on a running EC2 instance; the finding and fix described below were repeated for a Node image. cosign signing and provenance were not carried over. Since 2026-12-07 the private repository ran 72 push pipelines on `dev` and `main`: 41 deploys to dev and 22 to production passed, and the Trivy gate refused a build again on 2026-12-07 (fixable HIGH findings in the runtime image's Alpine packages, fixed the same night). |

### What the scan caught
The first real pipeline run failed the Trivy gate: four fixable HIGH findings (`urllib3`, `msgpack`, `setuptools`) that
live inside `pip` and its bundled wheel in the `python:3.13-slim` base. The app is stdlib-only, so the Dockerfile now
removes `pip`, `setuptools` and `ensurepip`. Removing them in a later layer was not enough: Trivy still reported the
packages from the base layer. The final stage is therefore `FROM scratch` plus `COPY --from=prepare / /`, which flattens
the cleaned filesystem into one layer, so the scanned image is exactly what runs. Only that final stage's result is
claimed here; the gate stays at `--exit-code 1`.

## Next improvements
Pin the base image by digest; add an integration test job that runs against the built
container; add release tagging (semver) and a changelog; publish a Helm chart or Kustomize base from the
same pipeline (see project 03).

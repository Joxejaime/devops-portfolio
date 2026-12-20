# 03 · Kubernetes delivery with Kustomize and Argo CD (GitOps)

The same service deployed to Kubernetes with production-grade defaults. Git is the source of truth:
promoting a release is a pull request that bumps an image tag, and Argo CD reconciles the cluster to
what is merged.

![GitOps promotion flow](docs/schematics/03a-gitops-promotion.svg)

<sub>Source: [`03a-gitops-promotion.mmd`](docs/schematics/03a-gitops-promotion.mmd) · [all schematics](docs/schematics/README.md)</sub>


![Manifest guardrails](docs/schematics/03b-manifest-guardrails.svg)

<sub>Source: [`03b-manifest-guardrails.mmd`](docs/schematics/03b-manifest-guardrails.mmd) · [all schematics](docs/schematics/README.md)</sub>


## Layout
```
k8s/base/             Deployment, Service, HPA, PDB, NetworkPolicies, Ingress, ServiceAccount
k8s/overlays/dev|prod namespace (Pod Security "restricted"), replicas, resources, host, image tag
argocd/               AppProject (scoped repo/destinations), dev app (auto-sync), prod app (manual)
scripts/policy_check.py  executable guardrails; scripts/test_policy_check.py proves they reject bad input
```

## What it demonstrates
- **Pod hardening:** non-root, read-only root filesystem, no privilege escalation, all capabilities
  dropped, `RuntimeDefault` seccomp, no service-account token, namespace enforcing Pod Security `restricted`.
- **Resilience:** zero-unavailable rolling updates, startup/liveness/readiness probes, HPA, PDB
  (`minAvailable: 2` in prod), zone topology spread (hard in prod).
- **Network least privilege:** default-deny ingress and egress, then only ingress-nginx and monitoring
  may reach port 8080.
- **Transport and provenance:** the Ingress terminates TLS and redirects HTTP (the policy checker fails a host with
  no `spec.tls` entry). The promote workflow runs `cosign verify` against the publish workflow's identity before it
  opens a pull request, and records the image **digest** in the overlay, not just the tag. Run once on `main`
  (see the table below). CI serves the prod host over TLS with a certificate made for the run; cert-manager is not used.
- **GitOps controls:** AppProject limits repos, namespaces and cluster-scoped kinds; dev auto-syncs and
  self-heals; prod requires an explicit sync after a reviewed merge; HPA-owned replicas are ignored in diffs.
- **Policy as code with tests:** `policy_check.py` enforces the rules above on the *rendered* manifests,
  and 16 tests prove it fails on root users, writable filesystems, `:latest`, missing limits/probes/HPA/PDB,
  weak Pod Security labels, host networking and a missing default-deny.

## Use it
```bash
# render and check locally (needs kustomize)
kustomize build k8s/overlays/prod | python3 scripts/policy_check.py
python3 -m unittest scripts/test_policy_check.py

# on a cluster with Argo CD and ingress-nginx installed
kubectl apply -f argocd/project.yaml -f argocd/application-dev.yaml -f argocd/application-prod.yaml
```
Image names and repository URLs already point at `Joxejaime/devops-portfolio`; change them if you fork this.

## Verification status
| Check | Status |
|---|---|
| `kustomize build` for dev and prod (9 resources each) | Run: pass |
| Policy checks on both rendered overlays | Run: pass |
| 16 policy tests, including rejection cases | Run: pass |
| GitHub Actions on the pull request: `kustomize build`, strict kubeconform schema validation (core resources and Argo CD CRDs), policy checks for dev and prod, policy-checker tests | **Run on GitHub: pass.** |
| Automated image-tag promotion PR (`promote` job) | **Run on GitHub: pass** on 2026-12-20 ([run](https://github.com/Joxejaime/devops-portfolio/actions/runs/50590542595), manual dispatch for `dev`): it verified the signature, pinned the digest, checked the promoted manifests and opened [#141](https://github.com/Joxejaime/devops-portfolio/pull/141) by itself. It was merged the same day. Checks do not start on their own for a pull request opened with the workflow's token, so it had to be closed and reopened first. **The first run, on 2026-11-30, failed** ([run](https://github.com/Joxejaime/devops-portfolio/actions/runs/46509434165), manual dispatch for `dev`). It verified the published image's signature, resolved its digest (`sha256:b23962e2…`) and committed the overlay change to a branch. The run ended red at its last step: opening the pull request needs the repository setting "Allow GitHub Actions to create and approve pull requests", which was off, so I opened [#106](https://github.com/Joxejaime/devops-portfolio/pull/106) by hand. Its CI caught a real bug on the way: with the digest in the overlay the pod never became Ready, because `kind load` stores an image without its registry digest name; the job now pulls the digest on the node itself. #106 merged green. |
| Argo CD sync on a throwaway kind cluster (CI job "Argo CD sync on a kind cluster") | **Run on GitHub: pass.** CI installs Argo CD v2.14.2 on Kubernetes 1.31, registers the `release-tracker` project and the dev application at the commit under test, waits for `Synced`, checks that all 9 resources exist, then deletes the default-deny NetworkPolicy and requires Argo CD to recreate it (self-heal). The result is written to the job summary. |
| Pods and metrics in that cluster | **Run on GitHub: pass.** The job builds the real application image from project 01 under the overlay's tag (or pulls the pinned digest once the overlay has one), loads it into the cluster, installs metrics-server, and requires the Deployment to roll out, every workload resource Argo CD manages to be Healthy and the HPA to read CPU (2% in the run). |
| `cosign verify` of the published image (CI job "Verify the signature of the published image") | **Run on GitHub: pass.** It finds the newest successful publish run of workflow 01 on `main`, verifies `ghcr.io/joxejaime/release-tracker:sha-<commit>` against that workflow's keyless identity, and prints the image digest to the job summary. |
| **Production sync, promotion and rollback** on a three-zone kind cluster (CI job "Production sync, promotion and rollback on kind", `scripts/prod_drill.sh`) | **Run on GitHub: pass** on 2026-12-20 ([run](https://github.com/Joxejaime/devops-portfolio/actions/runs/50598748700)), with the published images pinned by digest and ingress-nginx in front. See the next section. |
| Not run | A persistent cluster that people can reach, a real certificate issuer, and the HPA under load. |

## The production drill
The job gives Argo CD a private copy of this repository, so it can merge and revert without touching the real one, and then
does what a person would do. Measured on 2026-12-20:

| Step | Result |
|---|---|
| Register the prod application | Stays `OutOfSync` and deploys nothing by itself |
| A person syncs release A | Synced and Healthy in 19 s: pods in 3 zones, TLS verified, HTTP redirected (308) |
| Another namespace calls the pods directly | Blocked by the default-deny NetworkPolicy |
| Merge release B | Nothing changes until the sync; then B serves every request after 15 s |
| `git revert`, then sync | Release A serves every request again after 11 s |
| Requests sent during promotion and rollback | 579, and all 579 answered with 200 |

**What this does not prove:** the cluster lives for a few minutes on one machine, its three zones are labels, and the requests
come one after another from a single client. Both images were pulled onto the nodes beforehand, so the times leave
out the download. Writing the drill also showed a gap in the manifests: the Ingress
forwarded every path, `/metrics` included. It now lists only `/api` and `/healthz`, the policy check rejects an Ingress that exposes
`/metrics`, and the drill requires a 404 for it from outside.

## What the cluster run caught
The first CI run never left `Unknown`: Argo CD compared the Deployment and failed with `.status.terminatingReplicas: field not declared in schema`. The runner's default kind node reports status fields that Argo CD 2.14's bundled schema does not know. The sync itself had worked ("successfully synced (all tasks run)"), but the comparison could not finish. The fix was pinning the cluster to Kubernetes 1.31, the version the manifests are already validated against, and the comment in the workflow says why.

## Next improvements
Sealed Secrets or External Secrets for config; Argo CD ApplicationSet to generate environments; Argo
Rollouts for canary/blue-green; Kyverno or Gatekeeper to enforce the same policy in-cluster; ServiceMonitor
for the Prometheus Operator (the pod annotations assume annotation-based discovery).

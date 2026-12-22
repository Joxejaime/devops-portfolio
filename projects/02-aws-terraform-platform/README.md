# 02 · AWS platform with Terraform

Infrastructure as code for running the container from project 01 on AWS: a multi-AZ VPC, ECS Fargate
behind an Application Load Balancer, autoscaling, alarms, and a pipeline that plans on pull requests and
applies only through a protected environment, authenticated with short-lived OIDC credentials.

## What has run, and what has not

| Part | Status |
|---|---|
| Keyless OIDC roles (one plan role, one apply role per environment), state bucket bootstrap, VPC module | **Applied to a real AWS account** (adapted, in the private FutIn repository) and deployed through by GitHub Actions on every push to `dev`, and since 2026-12-10 to a second environment, production, from `main`. Since 2026-11-28 its infrastructure changes also go through a plan-on-push, manual-apply pipeline in a GitHub Environment (its latest run, on 2026-12-14: Checkov 425 passed, 0 failed, 64 skipped with written reasons) |
| Network, single-server and ECS service modules | 22 `terraform test` runs on GitHub against a mocked AWS provider (8, 5 and 9: subnet maths, NAT count, no port 22, encrypted disk, a role that cannot delete snapshots, private tasks, rollback of a bad release, input validation) |
| Ansible roles that turn an empty Ubuntu 24.04 into the running service, and restore its data | **Run in CI in containers**: lint, set up, lose, recover, a second run that changes nothing, checks. Project 08 also [loses a whole server](../08-disaster-recovery-autopilot/README.md#losing-the-whole-server) and rebuilds it with them |
| The same roles on AWS (`envs/dev-host`, through Session Manager) | **Run on AWS on 2026-12-21** ([drill](docs/dev-host-drill.md)): an empty server set up in 261 s, a second run with 0 changes, then the server deleted with its disk and rebuilt with its data in 381 s. Steps run by hand, not by drpilot. FutIn runs its own copy of the roles on the server itself; in its first dev drill they failed (the restore skipped itself on demo data and still reported success), and after fixes they **passed**: data back and checked 7:50 after the failure, 19 of 19 tables, against 12:52 for FutIn's scripts on the same setup ([four runs](docs/futin-drill-2026-12-21.md)) |
| Every module and environment | `fmt`, wiring check, `init` and `validate` for bootstrap, dev, dev-host and prod, TFLint and Checkov on every change |
| ECS Fargate service, ALB, autoscaling, multi-AZ and prod layout | **Applied to a real AWS account, tested and deleted** on 2026-12-20 ([results](docs/aws-drill.md)): a rollout, an automatic rollback of a broken release and the loss of a task, with all 909 requests answered. It does not run permanently, autoscaling was not triggered, and the `ecs-service` module has no `terraform test` runs |
| `terraform plan` and `apply` in this repository's CI | Skipped here: no AWS role is configured for this repository. They run in FutIn's account |

![AWS architecture](docs/schematics/02a-aws-architecture.svg)

<sub>Source: [`02a-aws-architecture.mmd`](docs/schematics/02a-aws-architecture.mmd) · [all schematics](docs/schematics/README.md)</sub>


![Plan and apply flow with OIDC](docs/schematics/02b-terraform-delivery.svg)

<sub>Source: [`02b-terraform-delivery.mmd`](docs/schematics/02b-terraform-delivery.mmd) · [all schematics](docs/schematics/README.md)</sub>


## Layout
```
bootstrap/        one-time: encrypted, versioned S3 state bucket + GitHub OIDC roles
modules/network/  VPC, public/private subnets across 2-3 AZs, NAT (shared or per-AZ), flow logs
modules/ec2-host/     one Ubuntu server: address, role, security group; no SSH and no user data
modules/ecs-service/  cluster, task def, ALB, security groups, autoscaling, alarms, IAM
envs/dev/         cheap: 1 task, shared NAT, HTTP allowed
envs/dev-host/    cheapest: the single-server layout FutIn uses, no NAT gateway, configured by Ansible
envs/prod/        resilient: 3 AZs, NAT per AZ, HTTPS-only (ACM cert required), deletion protection
ansible/          recover.yml and its roles: baseline, docker, app, restore, verify
scripts/aws_drill.sh      applies envs/prod, tests it and deletes it (costs money)
scripts/check_wiring.py   static module-wiring checker that needs no provider download
```

## What it demonstrates
- **Reusable modules with validated inputs** (CIDR must be /16, image can't be `:latest`, AZ count 2-3).
- **Environment parity with deliberate differences** in `envs/` rather than copy-pasted modules.
- **Secure defaults:** tasks in private subnets with no public IPs; task security group accepts only the
  ALB; ALB drops invalid headers; default security group locked down; TLS 1.3 policy; flow logs;
  state bucket versioned, encrypted, public-access-blocked, TLS-only; non-root, read-only-rootfs container.
- **Safe delivery:** circuit-breaker rollback on failed deployments, autoscaling that owns the replica
  count (`ignore_changes`), separate task *execution* and *task* roles (task role starts empty).
- **Keyless CI auth:** GitHub OIDC, no stored access keys. Subjects are matched with `StringEquals`
  and no wildcard: the plan role trusts only `pull_request` jobs, and there is **one apply role per
  environment** trusting only that environment. The apply policy has no default on purpose.
  The branch half of the rule lives on the GitHub Environment, not in IAM — see
  [`docs/github-setup.md`](docs/github-setup.md), which is required reading before the first apply.
- **Native S3 state locking** (`use_lockfile`, generally available from Terraform 1.11), so no DynamoDB table to run.

## The single server: Terraform makes it, Ansible configures it

Fargate needs no server setup, so `envs/dev` and `envs/prod` have no Ansible. FutIn runs on one server, and a server has
to be configured again when it is lost. `envs/dev-host` is that layout, and [`ansible/recover.yml`](ansible/recover.yml) is the
runbook as code:

| Tag | What it does | Where it comes from |
|---|---|---|
| `baseline` | Packages, swap, Docker | the order of FutIn's own first-boot script |
| `deploy` | `release-tracker`, PostgreSQL, the orders service and a nightly snapshot | the image [01](../01-secure-cicd-pipeline/README.md) signed, at the digest [03](../03-k8s-gitops/README.md) promoted after checking the signature, so recovering is not a way around the release gates |
| `restore` | The newest snapshot that proves itself, or one named with `-e restore_snapshot=NAME` | [08](../08-disaster-recovery-autopilot/README.md)'s `recover.py` |
| `verify` | Health, data checks, row counts at least the restored snapshot's, and a test order; changes nothing | 08's data checks |

- **Safe to repeat.** A second run changes nothing. `restore` only fills an empty database; replacing live data takes
  `-e restore_replace_data=true`, and a copy of what is replaced stays on the server. Data it would keep must hold
  at least as many rows as the newest snapshot, or the run stops and says why: an app that seeds demo data at start makes a
  new database look in use, which is how [FutIn's first drill](docs/futin-drill-2026-12-21.md) skipped its restore and still passed.
  Molecule now replays that case in CI. A seeded database with *more* rows than the snapshot would still pass.
- **Per-task timings.** `ansible.cfg` turns on `profile_tasks`, so every run ends with its slowest tasks.
- **No SSH.** It connects through Session Manager and finds the server by its Name tag, so a replacement needs no edit.
  Or it runs on the server itself ([`inventory/local.yml`](ansible/inventory/local.yml)), started by SSM Run Command: no
  transfer bucket and no extra permission. FutIn runs its copy of these roles that way.
- **Waits for a new server.** It starts only after the server accepts a session and its first boot (cloud-init) has finished.
- **No secret to hand over.** The database password is generated on the server; the server reads snapshots with its role.

```bash
cd ansible && pip install -r requirements.txt && ansible-galaxy collection install -r requirements.yml
molecule test                                  # needs only Docker: sets up a server, loses it, recovers it
ansible-playbook recover.yml                   # AWS: needs envs/dev-host applied, see inventory/aws_ec2.yml
ansible-playbook -i inventory/local.yml recover.yml   # on the server itself, started by SSM Run Command
```

**Using it for another product.** Product values are variables, so the tasks stay the same:

| Role | What to change |
|---|---|
| `baseline`, `docker` | Nothing (`baseline_swap_mb` if you like) |
| `restore` | `restore_command`, `restore_check_command`, the database names, `restore_probe_table`, `restore_restart_services` |
| `verify` | `verify_urls`, `verify_command` (or `verify_against: ""` where no snapshot exists yet) |
| `app` | Replace it: this one is written for `release-tracker` and the orders service |
| inventory | Name tag, region, file-transfer bucket, snapshot store |

**What the container tests do not prove:** the Session Manager connection, the instance role reading S3, swap (a container
cannot add it) and real timings. The [AWS drill](docs/dev-host-drill.md) covered the first, the second and the timings. Docker comes from its repository at the current version, not a pinned one.

## Use it
```bash
# 1. state bucket + OIDC roles (once, with admin credentials)
cd bootstrap
terraform init && terraform apply -var state_bucket_name=<unique> -var github_repository=<you>/<repo> \
  -var 'apply_policy_arns=["arn:aws:iam::<account>:policy/<scoped-policy>"]'
# then wire up GitHub: see docs/github-setup.md (environments, deployment branches, variables)

# 2. an environment
cd ../envs/dev
cp backend.hcl.example backend.hcl && cp terraform.tfvars.example terraform.tfvars   # edit both
terraform init -backend-config=backend.hcl
terraform plan && terraform apply
curl "$(terraform output -raw url)/healthz"
# tear down: terraform destroy   (dev only; prod has deletion protection)
```
Cost note: the NAT gateway and ALB bill hourly even when idle. Use `dev` for experiments and destroy it
afterwards. Check current AWS pricing before leaving anything running.

## Verification status
| Check | Status |
|---|---|
| `fmt -check` (parses all HCL) | Run: pass. CI runs `terraform fmt -recursive -check -diff` on every change and it passes; an earlier local run used OpenTofu 1.10.6 on the same HCL. |
| `scripts/check_wiring.py` (arguments match module variables, required vars supplied, outputs exist) | Run: pass; also proven to catch 4 injected mistakes |
| GitHub Actions on the pull request: `terraform fmt`, wiring check, `terraform init` (no backend) + `validate` for `bootstrap`, `envs/dev`, `envs/dev-host` and `envs/prod`; 22 plan-level `terraform test` runs on all three modules against a mocked AWS provider; ansible-lint and Molecule on the roles; TFLint; Checkov | **Run on GitHub with Terraform 1.13.0: pass.** (`required_version` is `>= 1.11.0`; an earlier run used OpenTofu 1.10.6 on the same HCL.) Validation checks syntax and provider schemas, not real AWS behaviour. Checkov's first 21 findings were triaged: each is skipped inline (`#checkov:skip=ID:reason`) with a written reason, and the scan stays report-only (`soft_fail`) until you decide to make it gate merges. |
| `envs/prod` applied to a real AWS account (`scripts/aws_drill.sh`, from my machine) | **Run: pass** on 2026-12-20, then destroyed. See [`docs/aws-drill.md`](docs/aws-drill.md) |
| `terraform plan` / `apply` in this repository's CI | **Skipped here**, because no AWS role is configured for this repository. Plan and apply run in FutIn's account (next row). |
| Applied to a real AWS account (FutIn, private repository) | **Yes, adjusted to its needs, and running.** The network module (with NAT and flow logs made optional), the state-bucket and OIDC bootstrap and the OIDC deploy role were applied to a real AWS account and deployed through by GitHub Actions. The first apply failed on two provider details `validate` cannot see (a `for_each` keyed on a value known only after apply, and an apostrophe AWS rejects in a rule description), and the first deploy failed until the role trusted GitHub's repository-id form of the OIDC subject. One server per environment takes the place of the ECS service and multi-AZ layout until the product's written scale-up conditions are met. Its copy of the Ansible roles failed its first dev drill on 2026-12-21, was fixed, and [passed](docs/futin-drill-2026-12-21.md) the same night (one run, on dev). |

The AWS provider is pinned to `~> 5.80` here on purpose. A Dependabot bump to 6.70 failed this project's CI checks,
so moving to 6.x is a planned migration. Project 05 already runs on 6.x and passes its own checks.

### Checkov triage
The first scan reported 21 findings. None were hidden: every skip sits next to its resource with the reason.
Accepted as cost/scope trade-offs for a portfolio account: S3 access logging, replication and KMS on the state bucket
(SSE-S3, versioning and public-access-block are on), KMS on log groups and the SNS topic (CloudWatch alarms cannot
publish to an AWS-managed-key topic), per-environment log retention, ALB access logs and WAF, and ALB deletion
protection (a variable: on in prod, off in dev). Those that are real hardening work are listed below.

## Next improvements
Remote module versioning, per-environment IAM boundary for the apply role, WAF on the ALB, Secrets
Manager integration for the task, a Route 53 + ACM module, cost estimation (Infracost) in PRs, and
`host-rebuild-dev` driven by drpilot on AWS rather than by hand.

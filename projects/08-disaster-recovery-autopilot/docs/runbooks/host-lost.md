# The application server is gone

**Alert:** project 04's `TargetDown` for `release-tracker`, from a target labelled `environment: dev`, `platform: host`.
**Automation:** [`host-rebuild-dev`](../../playbooks/host-rebuild-dev.yaml) starts by itself. Production has no playbook: a person decides.

## First two minutes
1. Read the incident drpilot opened. If a step is running, let it finish: do not run Terraform or Ansible next to it.
2. If it says `escalated`, read the last step. Its line names the Ansible task that failed and why.

## Doing it by hand
Run the same steps in the same order. Each can be repeated: a second run changes nothing that is already right.

```bash
cd projects/02-aws-terraform-platform/envs/dev-host && terraform init -backend-config=backend.hcl && terraform apply
cd ../../ansible && ansible-playbook recover.yml --tags baseline,deploy
ansible-playbook recover.yml --tags restore
ansible-playbook recover.yml --tags verify
```

| It stopped at | Usual reason |
|---|---|
| "found no server to work on" | The server is not running yet, or its Name tag differs from `ansible/inventory/aws_ec2.yml` |
| "Wait until the server accepts a session" | Session Manager has not registered it: check the instance role and outbound HTTPS |
| "no snapshot verified" | Every snapshot failed its checks. Nothing was restored. Keep the empty database and find an older copy in the bucket's versions |
| "already holds orders" | The database is not empty, so it was left alone. To replace it on purpose: `-e restore_replace_data=true` (a copy is kept in `before-restore/`) |

## What it cannot do
Writes made after the last nightly snapshot are lost. If the old server still exists but does not answer, Terraform
does not replace it: terminate it first, and only if you do not need its disk.

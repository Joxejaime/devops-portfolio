# `terraform apply` of the generated environments

On 2026-12-21 at about 00:13 UTC, I applied [`infra/services`](../../infra/services) unedited to a real AWS account in `us-east-2`,
with a local state file. Those are the `payments-api` dev and prod environments that `platformctl env add` generated. Then I
read the resources back from AWS and destroyed them.

| Check | Result |
|---|---|
| Apply | 10 resources in 7 s |
| A second plan | No changes |
| Image registries | Tags cannot be overwritten, every push is scanned, encryption is on, and only the 30 newest images are kept |
| Log groups | 30-day retention |
| Deploy role, dev | Only GitHub Actions on `main` or a `v*` tag of the service's own repository can assume it |
| Deploy role, prod | Only a job in that repository's `prod` environment can assume it |
| What the role can do | Push and pull its own registry, and nothing else |
| Destroy | 10 resources gone in 14 s, and nothing was left |

**Not covered:** the budget. The module creates it only when alert emails are given, and the generated files give none, so no budget
was made. Nothing was pushed to the registries, and the GitHub repository the roles trust does not exist.

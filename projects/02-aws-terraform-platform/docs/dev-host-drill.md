# AWS drill: one server, configured by Ansible, lost and rebuilt

On 2026-12-21, between 00:15 and 00:37 UTC, I applied [`envs/dev-host`](../envs/dev-host) to a real AWS account in `us-east-2`.
It was FutIn's account, with separate names and a VPC of its own. I configured the server with [`ansible/recover.yml`](../ansible/recover.yml)
through Session Manager, deleted the server with its disk, rebuilt it, and then destroyed everything. Ansible ran on my machine in a
container. The state file was local, and the snapshot and file-transfer buckets were made for the drill.

| Step | Result |
|---|---|
| Apply: 30 resources, no NAT gateway | 37 s; Session Manager reached the server 5 s later |
| First run on an empty Ubuntu 24.04 (`--tags baseline,deploy`) | Passed in 261 s, 17 changes. Waiting for the first boot took 5 s; starting the services took 58 s |
| The same run again | Passed in 138 s, **0 changes** |
| From outside | `/healthz` answered through the server's address |
| 5 orders, a snapshot, 2 more orders | The snapshot went to S3 through the server's own role, with no key on the server: 5 orders, 5 items |
| The server deleted with its disk | Deletion confirmed after 39 s |
| Rebuild: `terraform apply`, then all of `recover.yml` | Terraform 28 s (a new server, the same address), Session Manager 17 s, Ansible 294 s with 18 changes |
| What came back | A different server. **5 orders**: the snapshot's, without the 2 written after it. `/healthz` from outside |
| Destroy | 30 resources gone; both buckets emptied and deleted; a search for leftovers found none |

**381 s** from deleting the server to a checked service with its data, against the 30-minute target of project 08's `host-rebuild-dev`.

**What running it found**

- **Every region, or none.** The `aws_ec2` inventory read every region, and the account's organization denies `DescribeInstances`
  in one of them, so the whole inventory failed. It now reads only `AWS_REGION`. The container tests could not have shown this.
- **A first server needs its schema.** The orders service answered 503 until the deploy ran with `-e app_init_schema=true`. That
  is by design, since a rebuild must get its tables from the snapshot, but the first deploy has to say so.

**Cost:** under $0.05 by list prices (one `t3.small` for about 20 minutes, two in all, an address and two small buckets). I have
not checked the bill.

**What this does not prove:** that drpilot drives it. I ran the steps by hand, in the order `host-rebuild-dev` runs them. Swap was
added but never needed, nothing ran for long, and Docker was installed at its current version, not a pinned one.

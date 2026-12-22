# 0001. One EC2 host per environment

**Status:** accepted (dev since 2026-11-11, production since 2026-12-10).

## Context
FutIn had no users yet. The cost of the first deployment mattered more than its headroom. The page puts the two options at
about $14 a month for one `t3.micro` host (including the uptime check) against $40-50+ a month for ECS behind a load balancer
with a NAT gateway, before the first user.

## Decision
One `t3.micro` per environment running the API, PostgreSQL and Caddy in containers, with the VPC module, ECR, S3, Parameter
Store and alarms in Terraform adapted from [02](../../projects/02-aws-terraform-platform/README.md). The image, settings and backups
are kept portable so the move to ECS and RDS does not change them.

## Alternatives
- **ECS Fargate, an Application Load Balancer, a NAT gateway and RDS.** Rejected for now on cost. The Terraform for it is
  written and was rehearsed once on dev on 2026-12-14 (about 12 minutes to switch on, about 6 to switch off), then left off.

## Consequences (measured, 2026-12-07 to 2026-12-13 unless noted)
- Cost: $17.30 over 33 days on dev, about $0.52 a day; about $0.98 a day with production added.
- Load: average CPU 3.5% on dev and 3.4% on production, with a production peak of 48.0%. A 2026-11-30 read-only load test
  reached 1,365 requests a second with 0 errors.
- Not zero-downtime: one deploy measured about 7 seconds of 502 while the containers were replaced.
- A single host is a single point of failure. A stopped API was detected in 8 min 6 s and recovered in about 5 s once started.
- The `cpu-credits-low` alarm fired for 55 minutes on production's launch day, because a new server starts with 0 credits. Load did
  not use them up, so it is no reason to change the instance size (corrected 2026-12-20).

## What would change it
Three conditions, written on 2026-11-07, and any one is enough: the CPU credit alarm fires repeatedly or the server needs more than a
`t3.small`; users depend on the app and a day of lost data or a few minutes of downtime is no longer acceptable; or the app earns
enough to cover about $40 to $50 a month. None is met yet. The [capacity and cost model](../capacity-and-cost.md) shows where each stands.

# Showcase

This folder is the reading view of the portfolio. Start with the live product. Then read the three projects that it
is built from. Each page says what is proven and what is not.

The folders in [`../projects`](../projects) are the engineering record: eight stages of
[one delivery lifecycle](../projects/00-start-here/README.md#one-lifecycle). Each folder has its own tests, documents and CI workflow.

## Reading order

| Order | Page | Built from | In one sentence |
|---|---|---|---|
| **Start here** | [FutIn, the live product](4-fut-in.md) | 01 · 02 · 04 · 07 · 08 | A real app on AWS: Terraform, keyless deploys, verified backups, alarms, drills and measured uptime |
| **1** | [Delivery platform](1-delivery-platform.md) | 01 · 02 · 03 · 04 | One service from a commit to an on-call page: scanned and signed, built for AWS, deployed by GitOps, monitored against SLOs |
| **2** | [Reliability and recovery](2-reliability-and-recovery.md) | 05 · 07 · 08 | How the system stays up when parts fail, how SLOs and chaos tests prove it, and how it recovers with evidence |
| **3** | [Developer platform](3-developer-platform.md) | 06 | A paved road: one command makes a service that already obeys the rules |

## The reasons and the numbers behind FutIn

- [Decision records](decisions/README.md): four choices, the cost of each, and what would change it.
- [Capacity and cost model](capacity-and-cost.md): the cost, the load it has carried, and the probable limit.
- [SLO report](../projects/07-sre-reliability-lab/reports/futin-slo-2026-12-07_13.md): a week of real traffic against
  the objectives, and what the alarms cannot see at this volume.
- [drpilot against a real postmortem](../projects/08-disaster-recovery-autopilot/postmortems/evaluations/futin-2026-12-10.md):
  what the automatic draft got right and wrong.
- [Living scorecard](../scripts/scorecard/README.md): how a script makes the measured tables, and how CI checks them.

All eight component workflows run on GitHub.

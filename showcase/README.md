# Showcase

Three projects, plus an applied fourth, each assembled from the work in [`../projects`](../projects). The folders there stay the
engineering record: eight stages of [one delivery lifecycle](../projects/00-start-here#one-lifecycle), each with its own tests, docs and CI workflow. These three pages are
the reading view: what the project does, how it is built, and what has actually been proven.

| | Project | Built from | One line |
|---|---|---|---|
| **1** | [Delivery platform](1-delivery-platform.md) | 01 · 02 · 03 · 04 | One service from commit to on-call: scanned and signed, designed for AWS, deployed by GitOps, watched against SLOs |
| **2** | [Reliability and recovery](2-reliability-and-recovery.md) | 05 · 07 · 08 | Staying up when things fail, proving it with SLOs and chaos runs, and recovering with evidence |
| **3** | [Developer platform](3-developer-platform.md) | 06 | A paved road: one command produces a service that already meets the rules |
| **4** | [FutIn (applied)](4-fut-in.md) | 01 · 02 · 04 · 07 · 08 | A real product on AWS using these practices: Terraform, keyless deploys, verified backups, alarms and measured uptime |

Behind FutIn, the reasoning and the numbers:

- [Decision records](decisions/README.md): four choices, what each one cost and what would change it.
- [Capacity and cost model](capacity-and-cost.md): what it costs, what load it has carried and where the ceiling probably is.
- [SLO report](../projects/07-sre-reliability-lab/reports/futin-slo-2026-12-07_13.md): a week of real traffic against the objectives, and
  what the alarms cannot see at this volume.
- [drpilot against a real postmortem](../projects/08-disaster-recovery-autopilot/postmortems/evaluations/futin-2026-12-10.md): what the
  automated draft got right and wrong.
- [Living scorecard](../scripts/scorecard/README.md): how the measured tables are generated and checked.

All eight component workflows run on GitHub. Each page says what is proven and what is not.

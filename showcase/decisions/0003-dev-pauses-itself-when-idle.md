# 0003. The dev server stops itself when nobody uses it

**Status:** accepted, applied 2026-12-14. The first pause was observed the same day. The most it can save was measured on 2026-12-20.

## Context
Dev is used in bursts but ran all day. With production added, the last three days ran about $0.98 a day, about $29 a month
with dev always on.

## Decision
After 120 minutes without app requests, dev takes a backup and stops. The disk, data and address are kept. A small Lambda
behind a private start link starts it in about 2 to 3 minutes, and a push to `dev` starts a paused server before deploying.
The deploy role gained only `ec2:StartInstances` on that one instance.

## Alternatives
- **Leave dev always on.** The baseline, and what every cost figure on the page before 2026-12-14 reflects.

## Consequences
- Dev has no uptime check and no `backup-missing` alarm in this mode, because they would fire every night. Production keeps
  both.
- One pause was observed: last request about 06:35 UTC, backup at 08:45:03 UTC (a 725,847-byte dump, `checks=passed`),
  stopped when read at 08:52.
- One wake-up was timed: `/health` answered 200 about 31 s after the pipeline step that starts it. The private link itself
  was not timed.
- The bill was about $0.69 a day on 2026-12-15 to 2026-12-17 with dev stopped throughout, against about $0.98 with both servers on. So
  pausing saves at most about $0.29 a day; a week when dev is used would save less.

## What would change it
If a normal week shows little saving, or a wake-up delays a deploy badly enough to matter, go back to always on. The cost
comparison is in the [capacity and cost model](../capacity-and-cost.md).

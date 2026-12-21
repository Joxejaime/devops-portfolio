# 0004. An in-region probe drives the `app-down` alarm

**Status:** accepted (alarm in place since 2026-11-28; made faster on 2026-12-21, see Update).

## Context
The alarm for "the site is down" is the one that must page. Route 53 health checks publish their metrics only in
`us-east-1`, so an alarm on a Route 53 check has to live there too, and my organization's region policy blocks that region.

## Decision
A small Lambda in the server's own region calls `/health` every 5 minutes and publishes a metric; `app-down` alarms on that
metric after two failures in a row. Route 53 health checks still exist on production as a second, independent signal.

## Alternatives
- **An alarm on the Route 53 health check.** Rejected because the region policy blocks the region it must live in.
- **A probe every minute, or an alarm on a single failure.** Faster, at the price of more false pages. Not chosen yet.

## Consequences
- Detection is 5 to 10 minutes by design. The 2026-11-30 drill measured 8 min 6 s from stopping the API to the alarm, and
  nearly all of that is waiting for the second probe.
- A new account allows only 10 concurrent Lambda runs and will not reserve any, so the probe runs without a reservation. The
  reason is written next to the setting.
- The probe runs inside AWS, so on its own it would not see a problem that only affects users outside the region; production's Route 53 check, which probes from several locations, covers that.

## What would change it
Real users who expect the site up during matches. At that point a one-minute probe, or paging on a single failure, is worth
its false pages, and the burn-rate alarms (which have never fired) become the main signal.

## Update, 2026-12-21
Production's probe now runs every minute and tries again 5 s after a failed check. `app-down` fires when one run fails
both tries. The retry is there so one lost request does not page. Applied to production at about 20:12 UTC. The new
detection time is not measured yet, and alarm email delivery was not checked again after the change.

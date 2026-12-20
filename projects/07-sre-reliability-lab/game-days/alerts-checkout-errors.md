# Alert drill: checkout-error-injection, held for 15 minutes

**Verdict:** `PASSED` · 2026-12-20

| What happened | When |
|---|---|
| `CheckoutAvailabilityFastBurn` firing in Prometheus | 159 s after the fault |
| The same page in Alertmanager, receiver `pager` | 159 s after the fault |
| `CheckoutAvailabilitySlowBurn` firing, and suppressed by the page | 939 s after the fault |
| `CheckoutAvailabilityFastBurn` resolved | 309 s after the fault was cleared |

Bad-event ratio during the fault, from the service's own metrics: **29.3%** over 22,510 requests.

## Every alert that fired
| Alert | Severity | After |
|---|---|---|
| `CheckoutAvailabilityFastBurn` | page | 159 s |
| `CheckoutAvailabilityModerateBurn` | page | 339 s |
| `CheckoutAvailabilitySlowBurn` | ticket | 939 s |
| `CheckoutAvailabilityDrift` | ticket | 939 s |

## Checks
- PASS: no alert before the fault
- PASS: the experiment's own hypothesis held
- PASS: CheckoutAvailabilityFastBurn reached Alertmanager on the pager route
- PASS: CheckoutAvailabilitySlowBurn was suppressed while the page was active
- PASS: no alert fired for another SLO
- PASS: the page resolved after the fault

## What this does not prove
Prometheus had about 2 minutes of history, so its one-hour and longer windows held only those minutes and filled with errors quickly. With an hour of healthy traffic behind it, the simulator puts the page at 3 minutes. The receivers are placeholders: Alertmanager routed the page, and no person was paged.

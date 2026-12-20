# Alert drill: checkout-error-injection, held for 30 minutes

**Verdict:** `PASSED` · 2026-12-20

| What happened | When |
|---|---|
| `CheckoutAvailabilityFastBurn` firing in Prometheus | 223 s after the fault |
| The same page in Alertmanager, receiver `pager` | 223 s after the fault |
| `CheckoutAvailabilitySlowBurn` firing, and suppressed by the page | 941 s after the fault |
| `CheckoutAvailabilityFastBurn` resolved | 312 s after the fault was cleared |

Bad-event ratio during the fault, from the service's own metrics: **30.0%** over 45,008 requests.

## Every alert that fired
| Alert | Severity | After |
|---|---|---|
| `CheckoutAvailabilityFastBurn` | page | 223 s |
| `CheckoutAvailabilityModerateBurn` | page | 341 s |
| `CheckoutAvailabilitySlowBurn` | ticket | 941 s |
| `CheckoutAvailabilityDrift` | ticket | 941 s |

## Checks
- PASS: no alert before the fault
- PASS: the experiment's own hypothesis held
- PASS: CheckoutAvailabilityFastBurn reached Alertmanager on the pager route
- PASS: CheckoutAvailabilitySlowBurn was suppressed while the page was active
- PASS: no alert fired for another SLO
- PASS: the page resolved after the fault

## What this does not prove
Prometheus had about 60 minutes of history before the fault, so its six-hour and longer windows held only those minutes and filled with errors faster than they would in production. The simulator, which assumes full windows, puts the page at 3 minutes. The receivers are placeholders: Alertmanager routed the page, and no person was paged.

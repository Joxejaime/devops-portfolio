# Alert drill: checkout-latency-injection, held for 15 minutes

**Verdict:** `PASSED` · 2026-12-20

| What happened | When |
|---|---|
| `CheckoutLatencyFastBurn` firing in Prometheus | 138 s after the fault |
| The same page in Alertmanager, receiver `pager` | 138 s after the fault |
| `CheckoutLatencySlowBurn` firing, and suppressed by the page | 917 s after the fault |
| `CheckoutLatencyFastBurn` resolved | 287 s after the fault was cleared |

Bad-event ratio during the fault, from the service's own metrics: **100.0%** over 22,504 requests.

## Every alert that fired
| Alert | Severity | After |
|---|---|---|
| `CheckoutLatencyFastBurn` | page | 138 s |
| `CheckoutLatencyModerateBurn` | page | 319 s |
| `CheckoutLatencySlowBurn` | ticket | 917 s |
| `CheckoutLatencyDrift` | ticket | 919 s |

## Checks
- PASS: no alert before the fault
- PASS: the experiment's own hypothesis held
- PASS: CheckoutLatencyFastBurn reached Alertmanager on the pager route
- PASS: CheckoutLatencySlowBurn was suppressed while the page was active
- PASS: no alert fired for another SLO
- PASS: the page resolved after the fault

## What this does not prove
Prometheus had about 2 minutes of history, so its one-hour and longer windows held only those minutes and filled with errors quickly. With an hour of healthy traffic behind it, the simulator puts the page at 9 minutes. The receivers are placeholders: Alertmanager routed the page, and no person was paged.

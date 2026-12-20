# Alert drill: checkout-latency-injection, held for 30 minutes

**Verdict:** `PASSED` · 2026-12-20

| What happened | When |
|---|---|
| `CheckoutLatencyFastBurn` firing in Prometheus | 339 s after the fault |
| The same page in Alertmanager, receiver `pager` | 339 s after the fault |
| `CheckoutLatencySlowBurn` firing, and suppressed by the page | 967 s after the fault |
| `CheckoutLatencyFastBurn` resolved | 308 s after the fault was cleared |

Bad-event ratio during the fault, from the service's own metrics: **100.0%** over 44,995 requests.

## Every alert that fired
| Alert | Severity | After |
|---|---|---|
| `CheckoutLatencyFastBurn` | page | 339 s |
| `CheckoutLatencyModerateBurn` | page | 399 s |
| `CheckoutLatencyDrift` | ticket | 937 s |
| `CheckoutLatencySlowBurn` | ticket | 967 s |

## Checks
- PASS: no alert before the fault
- PASS: the experiment's own hypothesis held
- PASS: CheckoutLatencyFastBurn reached Alertmanager on the pager route
- PASS: CheckoutLatencySlowBurn was suppressed while the page was active
- PASS: no alert fired for another SLO
- PASS: the page resolved after the fault

## What this does not prove
Prometheus had about 60 minutes of history before the fault, so its six-hour and longer windows held only those minutes and filled with errors faster than they would in production. The simulator, which assumes full windows, puts the page at 9 minutes. The receivers are placeholders: Alertmanager routed the page, and no person was paged.

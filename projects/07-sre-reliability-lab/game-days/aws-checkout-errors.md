> Run on 2026-12-21 at about 00:35 UTC from my machine, over the internet, against the demo service on a `t3.small` in AWS `us-east-2` (02's [server drill](../../02-aws-terraform-platform/docs/dev-host-drill.md)), not on localhost. Unedited output of `chaos/runner.py`, with only the admin token changed.

# Chaos experiment: checkout-error-injection

**Verdict:** `HYPOTHESIS_HELD`

## Hypothesis
If 30% of /checkout requests start failing with HTTP 500, the blast radius stays on /checkout,
the failure is visible in client-side error ratio and the checkout-availability SLO signal, and the
service returns to a healthy steady state within 15 seconds of the fault being removed.

## Measurements (client-side)
| Phase | Requests | Error ratio | Slow ratio | p50 | p95 |
|---|---|---|---|---|---|
| Steady state | 195 | 0.0% | 0.0% | 225 ms | 246 ms |
| During fault | 500 | 26.8% | 0.0% | 225 ms | 248 ms |
| Control route during fault (`/catalog`) | 100 | 0.0% | 0.0% | 227 ms | 249 ms |
| After clearing | 85 | 3.5% | 0.0% | 227 ms | 247 ms |

Server-side SLI bad-event ratio during the fault (from the service's own `/metrics`): **26.7%**.

Recovery: 3.4 s after the fault was cleared. The recovery check uses a 3 s sliding window, so it cannot report less than that: the fault itself is removed instantly.

## Checks
- PASS: fault visible to clients
- PASS: fault visible in the server-side SLI
- PASS: control route unaffected
- PASS: recovered within the limit

## SLO projection
Observed bad-event ratio during the fault: **26.8%**, a burn rate of **268.0x** against a 99.9% objective.
If it persisted, the alert policies would behave as follows (simulated, one-minute resolution):

| Policy | Severity | Fires | After |
|---|---|---|---|
| FastBurn | page | yes | 4 min |
| ModerateBurn | page | yes | 12 min |
| SlowBurn | ticket | yes | 30 min |
| Drift | ticket | yes | 30 min |

Alerts the scenario expects to fire in the compose stack: CheckoutAvailabilityFastBurn.

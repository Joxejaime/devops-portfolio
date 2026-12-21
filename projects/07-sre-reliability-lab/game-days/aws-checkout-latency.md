> Run on 2026-12-21 at about 00:35 UTC from my machine, over the internet, against the demo service on a `t3.small` in AWS `us-east-2` (02's [server drill](../../02-aws-terraform-platform/docs/dev-host-drill.md)), not on localhost. Unedited output of `chaos/runner.py`, with only the admin token changed.
>
> Later on 2026-12-21, a code audit found that this version of the runner filed a request under the time it finished, and marked the end of the fault before the "clear" command returned. So the "After clearing" row includes requests of the fault phase. The "During fault" and control rows are not affected by this. The runner is fixed. A later reproduction on my machine traced the `/catalog` failures to Docker Desktop's port forwarding on the client side; see [On AWS](../README.md#on-aws).

# Chaos experiment: checkout-latency-injection

**Verdict:** `HYPOTHESIS_FAILED` (failed checks: control route unaffected; client error ratio <= 0.01)

## Hypothesis
If /checkout gains 400 ms of extra latency, no request fails (the availability SLI stays clean) but the
checkout-latency SLI breaks because responses exceed the 300 ms threshold. This confirms the two SLIs measure
different failure modes and that the latency SLO, not the availability SLO, is the one that alerts.

## Measurements (client-side)
| Phase | Requests | Error ratio | Slow ratio | p50 | p95 |
|---|---|---|---|---|---|
| Steady state | 181 | 0.0% | 0.0% | 228 ms | 248 ms |
| During fault | 502 | 11.3% | 99.8% | 630 ms | 5006 ms |
| Control route during fault (`/catalog`) | 102 | 11.8% | 11.8% | 232 ms | 5006 ms |
| After clearing | 175 | 2.9% | 14.9% | 233 ms | 640 ms |

Server-side SLI bad-event ratio during the fault (from the service's own `/metrics`): **98.7%**.

Recovery: 6.4 s after the fault was cleared. The recovery check uses a 3 s sliding window, so it cannot report less than that: the fault itself is removed instantly.

## Checks
- PASS: fault visible to clients
- PASS: fault visible in the server-side SLI
- FAIL: control route unaffected
- PASS: recovered within the limit
- FAIL: client error ratio <= 0.01

## SLO projection
Observed bad-event ratio during the fault: **99.8%**, a burn rate of **99.8x** against a 99% objective.
If it persisted, the alert policies would behave as follows (simulated, one-minute resolution):

| Policy | Severity | Fires | After |
|---|---|---|---|
| FastBurn | page | yes | 9 min |
| ModerateBurn | page | yes | 25 min |
| SlowBurn | ticket | yes | 57 min |
| Drift | ticket | yes | 57 min |

Alerts the scenario expects to fire in the compose stack: CheckoutLatencyFastBurn.

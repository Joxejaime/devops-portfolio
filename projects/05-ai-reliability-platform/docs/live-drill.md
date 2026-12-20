# Live drill: real models behind the gateway

Run on 2026-12-20 through Amazon Bedrock in `us-east-2`. Primary `us.amazon.nova-2-lite-v1:0`, fallback `us.amazon.nova-micro-v1:0`.

| Phase | Answered | By primary / fallback | Median, slowest | Primary circuit at the end | Tokens in / out |
|---|---|---|---|---|---|
| Healthy | 12 of 12 | 12 / 0 | 931 ms, 1432 ms | closed | 680 / 336 |
| Primary set to `us.anthropic.claude-haiku-4-5-20251001-v1:0`, which this account cannot use | 12 of 12 | 0 / 12 | 705 ms, 1183 ms | open | 131 / 258 |

In the second phase AWS refused 3 calls; the open circuit then skipped the primary 9 times.

## Checks
- PASS: healthy: the primary model answered everything
- PASS: outage: every request was still answered
- PASS: outage: the fallback model answered
- PASS: outage: the circuit opened, and later requests skipped the primary

## Two answers, as returned
- Primary: A **retry** is an action to repeat a failed operation in the hope of success.
- Fallback: A retry is the act of attempting something again after a previous failure.

## What this does not prove
12 short prompts per phase, one after another, from one machine. The second phase is a real refusal by the provider, not an outage of a model that was working. Nothing here measures answer quality or behaviour under load.

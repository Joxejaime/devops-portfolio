# Plan: logs and traces in FutIn

**Status: a plan, not run.** Written on 2026-12-20. The logs-to-trace drill in this project runs in CI only. FutIn
uses the SLO method from here, in CloudWatch, but not the logs and traces.

## What changes, and what does not

FutIn runs Caddy, the API and PostgreSQL on one server per environment, and CloudWatch already holds its metrics and
alarms. So the plan keeps CloudWatch and adds no new server or service to run.

| Piece | In this project | In FutIn |
|---|---|---|
| Trace and span ids in every request's log line | `release-tracker` does it | The API does the same |
| Collector | OpenTelemetry Collector in Compose | The same Collector, one more service in the server's Compose file |
| Traces stored in | Tempo | AWS X-Ray, through the Collector's `awsxray` exporter |
| Logs stored in | Loki | CloudWatch Logs, through the `awscloudwatchlogs` exporter |
| From a log line to its trace | Grafana, Loki to Tempo | CloudWatch Logs Insights finds the line, and its trace id opens the trace in X-Ray |
| Permission | none | The server's role can write to X-Ray and to one log group, and nothing else |

Running Loki, Tempo and Grafana on FutIn's server would take memory from the API on a small server. The managed
services cost nothing while idle.

## Steps, each one checked before the next

1. **The API logs its trace id.** Check: one request's log line and the trace id it returned match.
2. **The Collector runs in dev**, sending to X-Ray and CloudWatch Logs, with sampling at 10% plus every error. Check:
   the CPU and memory the Collector uses on the server, and the API's latency before and after.
3. **A fault in dev is followed from log to trace**, the same drill as `scripts/stack_drill.py`: make some requests
   fail, find one in Logs Insights by its status, and open its trace. The drill fails if the two disagree.
4. **Production**, only after a week in dev without a change in latency.

## Cost to check before step 2

As listed on AWS's pricing pages in December 2026, to confirm when the work starts:

- X-Ray: the first 100,000 traces recorded each month are free, then $5.00 per million.
- CloudWatch Logs: $0.50 per GB ingested and $0.03 per GB stored each month.

FutIn served 4,584 requests in the week to 2026-12-13 across both environments. At that volume both stay inside the
free tier or cost cents. The 10% sampling is there for when traffic grows, not for today.

## What this plan does not cover

- Metrics: they stay where they are, in CloudWatch.
- Alerts on logs: the burn-rate alarms already page on errors, so log-based alerts would page twice.

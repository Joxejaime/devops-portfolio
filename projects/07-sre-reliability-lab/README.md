# SRE Reliability Lab

**SLOs as code, burn-rate alerts generated from them, an incident simulator, and chaos experiments that
produce game-day reports.** One SLO file is the source of truth for the Prometheus rules, the alert
thresholds and the error-budget maths, and a small chaos runner checks that the system behaves the way
the SLOs claim.

The service under test (`demo/shop.py`) is deliberately tiny. The point is the reliability practice around it:
define what "good" means, alert on how fast the budget burns, rehearse failures, and write down what you learned.

```mermaid
flowchart LR
    S[slo/shop-api.yaml] -->|slogen generate| R[Prometheus recording<br/>and alert rules]
    S -->|slogen simulate / budget| X[Detection delay,<br/>budget consumed]
    D[Demo shop service<br/>/metrics] --> P[Prometheus] --> A[Alertmanager]
    R --> P
    C[chaos/runner.py] -->|inject fault| D
    C -->|client + server-side SLI,<br/>control route| G[game-days/ report]
```

![One SLO file drives the alerts; a chaos runner breaks the demo service](docs/schematics/01-architecture.svg)

<sub>Source: [`01-architecture.mmd`](docs/schematics/01-architecture.mmd) · [all schematics](docs/schematics/README.md)</sub>

![One week of FutIn's real requests put through the same error-budget method](docs/schematics/06-real-traffic-report.svg)

<sub>Source: [`06-real-traffic-report.mmd`](docs/schematics/06-real-traffic-report.mmd) · [all schematics](docs/schematics/README.md)</sub>

Also drawn: [SLO to alerts](docs/schematics/02-slo-to-alerts.svg), [alert routing](docs/schematics/03-alert-routing.svg),
[chaos experiment](docs/schematics/04-chaos-experiment.svg) and [delivery pipeline](docs/schematics/05-delivery-pipeline.svg).

## What it demonstrates

| Area | Where |
|---|---|
| SLOs as code: availability and latency SLIs defined as good/valid ratios, validated on load | `slo/shop-api.yaml`, `slogen/model.py` |
| Multi-window, multi-burn-rate alerting (14.4x / 6x / 3x / 1x, Google SRE Workbook policy) generated, not hand-written | `slogen/policies.py`, `slogen/rules.py`, `generated/shop-api.rules.yml` |
| CI fails if generated rules are stale relative to the SLO file | `make generate-check`, `.github/workflows/07-sre-reliability-lab.yml` (repository root) |
| Incident simulator: replay an incident, see which alert fires, how late, and how much budget was gone | `slogen/simulate.py` |
| Chaos experiments with a steady-state precondition, abort guardrail, control route and server-side SLI cross-check | `chaos/runner.py`, `chaos/scenarios/` |
| Alert routing and inhibition (pages vs tickets) | `observability/alertmanager.yml` |
| Dashboards provisioned as code | `observability/grafana/` |
| Runbooks tied to alerts, a game-day playbook, a postmortem template | `docs/`, `postmortems/` |
| Game-day log with findings and follow-ups | `game-days/` |
| An SLO report on real traffic, generated from dated counts and checked in CI | `reports/`, `scripts/real_traffic_report.py` |

## Quick start

Python 3.11+ and PyYAML. Docker is only needed for the full Prometheus/Alertmanager/Grafana stack.

```bash
pip install -r requirements.txt
make test            # 45 tests (about 30 s: they run real chaos experiments)
make generate        # regenerate generated/shop-api.rules.yml from slo/shop-api.yaml
make simulate        # replay a 30-minute, 5% error incident through the alert policies
make traffic-report  # regenerate the SLO report on FutIn's real traffic
python3 -m slogen budget --objective 99.9 --window 30d --good 9995000 --total 10000000

make demo            # demo service on :8081 (fault injection enabled, lab token)
make chaos-errors    # in another shell: 30% of /checkout fails for 20 s; writes game-days/checkout-errors.md
make up              # full stack: service, traffic, Prometheus, Alertmanager, Grafana (:3000)
```

### What the simulator says

```
$ make simulate
SLO 99.9% over 30d (error budget 0.1000%); incident: 5.0% errors for 30 min (burn rate 50.0x)

policy       severity  threshold  fires?    after   budget used at alert   clears after end
FastBurn     page        0.01440  yes       18 min                 2.20%              3 min
ModerateBurn page        0.00600  no            -                      -                  -
SlowBurn     ticket      0.00300  no            -                      -                  -
Drift        ticket      0.00100  no            -                      -                  -

Total error budget consumed by the incident: 3.47%
```

A 50x burn pages after 18 minutes, having already spent 2.2% of the monthly budget. The delay comes mostly from the
1-hour long window, which needs the average error ratio to cross 1.44% (5% x 17.3 min / 60 min); that is the price of
not paging on brief blips. See [`docs/slo-methodology.md`](docs/slo-methodology.md).

## Evidence: game days

Two experiments have been run against the demo service ([`game-days/`](game-days/README.md)):

| Experiment | Injected | Client-side | Server-side SLI | Control route | Verdict |
|---|---|---|---|---|---|
| checkout errors | 30% HTTP 500 for 20 s | 30.3% errors | 30.2% bad | 0.0% | hypothesis held |
| checkout latency | +400 ms for 20 s | 0% errors, 99.8% slow, p95 459 ms | 99.8% bad | 0.0% | hypothesis held |

The latency fault produced zero errors, so an availability-only alert would have stayed silent while the latency SLO
burned. The log also records the runner's own flaws that were found and fixed (an untested blast-radius claim,
a "recovery time" that was really the window length) and the follow-ups still open.

## Evidence: the alerts, for real

The same two faults, held for 15 minutes on 2026-12-20 with Prometheus and Alertmanager running:

| Fault | Page in Alertmanager | Ticket, suppressed by the page | Page resolved after the fault ended | Report |
|---|---|---|---|---|
| 30% errors on checkout | 159 s | 939 s | 309 s | [errors](game-days/alerts-checkout-errors.md) |
| +400 ms on checkout | 138 s | 917 s | 287 s | [latency](game-days/alerts-checkout-latency.md) |

Those runs started with two minutes of history, so the one-hour window filled with errors quickly. The same day I repeated them
([run](https://github.com/Joxejaime/devops-portfolio/actions/runs/50641637101)) with an hour of healthy traffic first and the fault held for 30 minutes:

| Fault | Page in Alertmanager | Simulator's estimate | Ticket, suppressed by the page | Page resolved after the fault ended | Report |
|---|---|---|---|---|---|
| 30% errors on checkout | 223 s | 3 min | 941 s | 312 s | [errors](game-days/alerts-checkout-errors-long.md) |
| +400 ms on checkout | 339 s | 9 min | 967 s | 308 s | [latency](game-days/alerts-checkout-latency-long.md) |

The latency page beat the estimate because the simulator assumes steady traffic. The experiment adds 25 requests a second to a background of
about 20 across all routes, so bad requests weigh more in the one-hour window.

**What this does not prove:** that production would page this fast. The six-hour and longer windows still held only about an hour of data, so
the tickets came earlier than they would with full windows, and the receivers are placeholders.

## Evidence: a week of real traffic

[SLO report, 2026-12-07 to 2026-12-13](reports/futin-slo-2026-12-07_13.md): FutIn's 4,584 requests put through this project's
error-budget maths. The latency objective (95% under 250 ms) was met with 50% of the allowance used, and the worst day burned at
0.73x. No server errors in 4,584 requests supports an availability of at least about 99.93%, if requests fail independently.

The report also found two gaps. Traffic is so low that production's fast burn alarm had enough requests to judge only 5% of the time, and
the slow one 12%; the rest of the time `OK` meant "not enough requests". And the alarms watch errors only: nothing pages when requests
get slow.

**What this does not prove:** that the alarms work, since none has fired on real traffic, or anything about a larger group of users.

## What has and has not been verified

| Verified (run in the build environment) | Not verified (needs a run) |
|---|---|
| All 45 tests pass, including live chaos experiments against the demo service; CI syntax-checks the generated rules with `promtool check rules` | The 1-day and 3-day windows with days of data in them: Prometheus starts empty in CI |
| Generated rules file is reproducible from the SLO file (`--check`) | A person being paged: the pager and ticket receivers are placeholders |
| **Alerts firing for real** (CI job "Alerts fire for real", 2026-12-20, [run](https://github.com/Joxejaime/devops-portfolio/actions/runs/50596670566)): both faults held for 15 minutes, each page reached Alertmanager on the pager route, suppressed its ticket and resolved; nothing fired for the other SLO | The same on AWS, or on traffic that people generate |
| Simulator and budget maths covered by tests and exercised from the CLI | |
| Config checks: rule file structure, dashboard JSON, compose file; the service, load generator, Prometheus and Alertmanager run from that compose file in CI | Grafana rendering with real data |

**Running live in a real product.** The game-day method (hypothesis, injection, observation, verdict, follow-ups) is
how FutIn's reliability work is done and recorded. Two game days ran on a development PC under Docker Desktop: container
crashes, a memory runaway, spoofed client addresses and a login load burst, then damaged backups and broken live data.
Then on the AWS server: stopping the API and a read load test (2026-11-30), and four rebuilds of a lost dev server, with and
without Ansible (2026-12-21, [the drills](../02-aws-terraform-platform/docs/futin-drill-2026-12-21.md)). A finding became running
infrastructure: the login-burst game day led to a CloudWatch alarm on low CPU credits, created by Terraform on the
live instance. It fires on every new server, because a T3 server starts with no CPU credits: for 55 minutes on production's
launch day (2026-12-10), and during the 2026-12-21 rebuilds, where one server ran at a throttled 10% CPU for the whole drill.
Dev now runs in unlimited credit mode, and there the alarm watches billed surplus credits instead. The chaos runner from
this project was not used there. The simulator and budget code have since been run on FutIn's CloudWatch
request counts (the report above), not on the server.

### On AWS

On 2026-12-21 I ran both experiments from my machine against the demo service on a server in AWS (02's
[server drill](../02-aws-terraform-platform/docs/dev-host-drill.md)), over the internet instead of on localhost.

| Experiment | Verdict | What happened |
|---|---|---|
| [30% of `/checkout` fails](game-days/aws-checkout-errors.md) | **Held** | 26.8% of checkout requests failed, `/catalog` stayed at 0%, recovered 3.4 s after the fault was cleared |
| [`/checkout` 400 ms slower](game-days/aws-checkout-latency.md) | **Failed** | 11.8% of `/catalog` requests also failed, after the 5 s client timeout, and 11.3% of checkout requests too |

The second is the useful one. On localhost the same experiment holds, so the blast radius is not contained on a real network. The
cause is not yet found. Every failed request stopped at the client's 5 s timeout, and the fault was never set on `/catalog`, so
these were requests that got no answer, not errors from the service.

**Ruled out on 2026-12-21, without AWS.** My first guess was the service's small connection queue: Python's
`ThreadingHTTPServer` holds 5 waiting connections by default, and a slow route plus a real round trip leaves more of them waiting.
I reran the same experiment in a container with 35 ms of delay added each way on its network, which gives the same 255 ms
answers as AWS before the fault. It held: 0% of `/catalog` failed, 0% of checkout, and the kernel counted 0 dropped connections.
A round trip alone does not cause it, and neither does that queue.

```sh
tc qdisc add dev lo root netem delay 35ms     # in a container started with --cap-add NET_ADMIN
python -m demo.shop &                         # SHOP_ADMIN_TOKEN=lab-only-token
python -m chaos.runner chaos/scenarios/checkout-latency.yaml
```

So the cause is in what the AWS run had and this one did not: the internet path from my machine, Docker publishing the port on the
server, or the `t3.small` itself.

**A code audit of the runner on 2026-12-21 found two bugs, now fixed, and one gap.**

| Finding | Effect on the AWS report | Fix |
|---|---|---|
| A request was filed under the time it finished, not the time it was sent | A request sent near the end of the fault that timed out 5 s later was counted as "after clearing". The AWS report's 2.9% errors after clearing are probably these, not new failures | Requests are filed under the time they were sent, and the runner waits for the fault's last requests before it counts |
| The end of the fault was marked before the "clear" command, not after it returned | Requests sent while that command was on its way still got the 400 ms, and counted as "after clearing" | The end is marked after the command returns. In the local rerun (35 ms ± 5 ms each way), slow requests after clearing went from 5.9% to 0% |
| A failed request was only "failed" | The report could not say if a timeout was in the connection or in the answer | Each failure is named: `connect timeout`, `read timeout`, `HTTP 500` and so on. The report also gives the count of `/catalog` requests that the service itself answered during the fault |

The 11.8% of `/catalog` failures during the fault are not explained by these bugs: they were requests sent during the fault.

**Reproduced on 2026-12-21, without AWS: the requests were lost in Docker Desktop's port forwarding, before the service.**
This machine has no Python on Windows, so the runner always runs in a Docker Desktop container, and so did the AWS run.
With the fixed runner, I ran the same experiment many times on my machine, in two ways:

| Path from the runner to the service | Added delay | Runs | Runs with `/catalog` failures | `/catalog` failed per run | Failure kind |
|---|---|---|---|---|---|
| Docker Desktop's published port | 70 ms | 7 (1 gave no result) | 5 of 6 | 0%, 1%, 2%, 6%, 8%, 11% | `connect timeout` |
| Container to container on one Docker network | 70 ms | 4 | 0 of 4 | 0% each time | - |
| Docker Desktop's published port | none | 1 | 0 of 1 | 0% | - |
| Linux runner, published port (no Docker Desktop) | 70 ms | 6 | 0 of 6 | 0% each time | - |
| Linux runner, container to container | 70 ms | 4 | 0 of 4 | 0% each time | - |

The two Linux rows ran on a GitHub-hosted runner on 2026-12-21 ([run](https://github.com/Joxejaime/devops-portfolio/actions/runs/50884866657)),
with the same commands and the same 70 ms delay. Docker's normal port publishing on Linux lost nothing, so the failures
come from Docker Desktop's forwarding, not from port publishing in general.

In the three runs with the most failures, checkout also failed (9% to 10%), and
the service counted 95, 96 and 90 `/catalog` requests for 102 sent: about one fewer for each failure. Those requests never
reached the service. The service's own listen queue dropped nothing (`ListenOverflows` 0).

The failures need both a real round trip and Docker Desktop's port forwarding. They start when the slow `/checkout`
keeps more connections open at the same time. The AWS run had the same pattern: both routes failed at almost the same
rate (11.3% and 11.8%), only during the fault, and every failure stopped at the 5 s timeout.

So the fault stays inside the service. The failures came from the network path of the test client.
The runner's report now says this by itself when the failed requests never connected and the service did not count them.

*What this does not prove:* I did not run the experiment on AWS again. The Linux runner had no real network between client and server, only the added delay. The AWS run's own failure kinds and service count
were not recorded, because the runner did not record them then. To confirm it, run the runner on AWS from a client that
is not behind Docker Desktop, for example a Linux host or the server itself.

```sh
# Docker Desktop, from this folder
docker run -d --name shop07 -p 18081:8081 -e SHOP_ADMIN_TOKEN=lab-only-token -v "$PWD:/src:ro" -w /src python:3.13-slim python -m demo.shop
docker run --rm --cap-add NET_ADMIN -v "$PWD:/src:ro" -w /src python:3.13-slim sh -c '
  apt-get update -qq && apt-get install -y -qq iproute2 >/dev/null && pip -q install -r requirements.txt &&
  tc qdisc add dev eth0 root netem delay 70ms &&
  python -m chaos.runner chaos/scenarios/checkout-latency.yaml --url http://host.docker.internal:18081'
```

## Limitations and next steps
One service, two fault types, single runs on one machine, and no real traffic mix in the experiments. The `/catalog` failures on AWS
were reproduced on my machine and traced to Docker Desktop's port forwarding, but not confirmed on AWS (see [On AWS](#on-aws)). Next: a downstream-dependency timeout scenario, a saturation scenario,
and a real postmortem once there is a real incident (`postmortems/` deliberately contains only a template: it would
be dishonest to invent incidents).

## Repository layout
```
slo/              SLO definitions (source of truth)     slogen/         generator, simulator, CLI
generated/        Prometheus rules (generated)          chaos/          experiment runner + scenarios
demo/             service under test + load generator   observability/  Prometheus, Alertmanager, Grafana
docs/             methodology, playbook, runbooks       game-days/      reports and findings log
postmortems/      template                              tests/          unit + live experiment tests
reports/          SLO report on FutIn's real traffic, with its data
```

## License
MIT

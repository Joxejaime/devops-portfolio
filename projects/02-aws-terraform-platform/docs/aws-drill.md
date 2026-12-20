# AWS drill: the production layout, applied and deleted

On 2026-12-20 [`scripts/aws_drill.sh`](../scripts/aws_drill.sh) applied [`envs/prod`](../envs/prod) to a real AWS account in `us-east-2`, tested it
and destroyed it. It ran from my machine with the container images project 01 publishes, pinned by digest.

| Step | Result |
|---|---|
| Apply: 56 resources, three zones, a NAT gateway in each, HTTPS | Serving 210 s after the apply started. HTTP redirects (301), and the two tasks sit in different zones with no public address |
| Roll out release B | Every answer came from release B 114 s after the apply started; 245 requests meanwhile, all 200 |
| Roll out an image that does not exist | ECS gave up and rolled back by itself after 302 s. Release B kept serving: 567 requests, all 200 |
| Stop one of the two tasks | A new task was healthy behind the load balancer after 59 s; 97 requests meanwhile, all 200 |
| Destroy | 56 resources gone in 265 s, and a search for leftovers found none |

This is the second run. The first, the same day, gave the same results except for one wrong number: it reported a replacement after
15 s because it counted the stopped task, which the load balancer still called healthy. The check now accepts only a task that did not exist before.

**Cost:** about $0.35 for both runs, estimated from list prices (NAT gateways are billed by the started hour). I have not checked the bill.

**What this does not prove:** that the layout holds up over time. It lived for under 20 minutes per run, with one client sending about
two requests a second, and the load balancer accepted only my address. No whole zone was taken away, autoscaling was never triggered, and
the two alarms stayed `OK` without being tested. The certificate was self-signed, the state was a local file, and the apply did not go
through this repository's pipeline.

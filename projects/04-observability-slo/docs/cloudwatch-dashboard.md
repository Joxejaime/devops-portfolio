# CloudWatch dashboard (the AWS side of the same idea)

The Grafana dashboard in this project is for the local stack. The running product (FutIn, private
repository) is on AWS, so its dashboard is a CloudWatch dashboard, written as code in Terraform
and created by the pipeline. The source is [`../cloudwatch/dashboard.tf`](../cloudwatch/dashboard.tf),
a copy of the file in the private repository.

One dashboard per environment (dev and prod), named after the environment:

| Widget | What it answers | Source |
|---|---|---|
| Alarm states | Is anything firing right now? Lists every alarm of that environment. | CloudWatch alarms |
| Site up | Is `/health` answering, from outside the server? | A probe Lambda, once a minute |
| Requests, server errors, slow requests | How much traffic, and how much of it fails or is slow? | The API's own counters, sent to CloudWatch |
| Server CPU | Is the one small server coping? | EC2 |
| CPU credit balance | Is the burstable server about to be throttled? (The risk found in an earlier game day.) | EC2 |
| Backups per day | Did the nightly backup run and verify? | The backup script |

Design choices:
- The alarm list is built from the module's own settings, so an environment that has no probe (a server that pauses itself)
  does not show an alarm that does not exist.
- A paused server shows gaps in the graphs, not errors.
- It is code, so a reviewer sees any change to it in a pull request, and a rebuilt environment gets it back automatically.

## Status
| Check | Status |
|---|---|
| Terraform format, validate, security scan and plan in CI | **Run on GitHub: pass** |
| Applied to the real dev environment through the pipeline (2026-12-20) | **Created.** Read back through the API. |
| Looked at in the AWS console | **Not done yet.** The layout has not been seen by a person. |
| Prod | **Not yet.** It arrives with the next release to production. |

# Decision records

Short records of the decisions behind FutIn's AWS platform: what was decided, what it cost, and what would change it.
Each one states only what the [FutIn page](../4-fut-in.md) and its [evidence](../evidence) already say, and links the
numbers back to it. The capacity and cost model that goes with them is [here](../capacity-and-cost.md).

| # | Decision | Status |
|---|---|---|
| [0001](0001-one-host-per-environment.md) | One EC2 host per environment instead of ECS, a load balancer and a NAT gateway | Accepted; the next environment is built and switched off |
| [0002](0002-verify-backups-by-restoring-them.md) | Restore every backup into a scratch database before it is uploaded | Accepted |
| [0003](0003-dev-pauses-itself-when-idle.md) | The dev server stops itself when nobody uses it | Accepted; saves at most about $0.29 a day |
| [0004](0004-in-region-probe-for-app-down.md) | An in-region probe, not a Route 53 health check, drives the `app-down` alarm | Accepted |

Format: context, decision, alternatives, consequences, and what would make me revisit it. A record that cannot say what
would change it is a preference, not a decision.

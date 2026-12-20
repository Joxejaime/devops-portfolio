# FutIn's production alarms, 2026-12-10

Six webhook payloads, one per alarm state change, in order. They replay the three alarms that fired while FutIn's production
server was being set up.

**Reconstructed, not exported.** The times come from the [postmortem](../../../../showcase/evidence/postmortem-2026-12-10-production-bring-up.md),
which took them from the CloudWatch alarm history. They are to the minute, so the seconds are always `:00`. FutIn uses CloudWatch
and not Alertmanager: the payload shape, the labels, the summaries and the fingerprints were written for this replay. No severity
is set, because the postmortem does not give one.

Run them with `make replay-futin`. The result is compared with the hand-written postmortem in
[the evaluation](../../postmortems/evaluations/futin-2026-12-10.md).

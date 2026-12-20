# FutIn's production alarms, 2026-12-10

Six webhook payloads, one per alarm state change, in order. They replay the three alarms that fired while FutIn's production
server was being set up.

**The times are real, the wrapping is not.** Each alarm's name, start and end come from CloudWatch's alarm history
(`DescribeAlarmHistory`, read 2026-12-20). FutIn uses CloudWatch and not Alertmanager, so the payload shape, the labels, the summaries
and the fingerprints were written for this replay. No severity is set, because the CloudWatch alarms do not have one.

Run them with `make replay-futin`. The result is compared with the hand-written postmortem in
[the evaluation](../../postmortems/evaluations/futin-2026-12-10.md).

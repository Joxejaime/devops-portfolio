"""Draw the 2026-11-30 drill from the CloudWatch data points it produced.

Data: GetMetricData (namespace Juega, dimension Environment=pickup-football-dev, 60 s periods, us-east-2) and
DescribeAlarmHistory for pickup-football-dev-app-down. This is a chart drawn from those values, not a console screenshot.
Run: python3 showcase/evidence/drill_chart.py
"""
from datetime import datetime as D
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as md
import matplotlib.pyplot as plt

def t(hm, s=0):
    h, m = map(int, hm.split(":"))
    return D(2026, 11, 30, h, m, s)

requests = {"21:14": 38111, "21:15": 73319, "21:16": 1784}  # per minute; every other minute in the window was 0 or 1
probes = [("21:09", 1), ("21:14", 1), ("21:19", 0), ("21:24", 0), ("21:29", 1), ("21:35", 1), ("21:39", 1), ("21:44", 1)]
events = [  # (time, label)
    (t("21:17", 41), "API stopped"),
    (t("21:25", 47), "app-down: ALARM"),
    (t("21:26", 59), "API started"),
    (t("21:30", 47), "app-down: OK"),
]
INK, MUTE, BLUE, RED = "#1f2933", "#6b7785", "#2a6fb0", "#c0392b"

fig, (a1, a2) = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True, gridspec_kw={"height_ratios": [1, 1]})
a1.bar([t(k) for k in requests], list(requests.values()), width=0.0006, color=BLUE)
a1.set_ylabel("Requests per minute")
a1.set_title("Load test, then an outage drill, on the real AWS server (2026-11-30, UTC)", loc="left", fontsize=11, color=INK)
a1.text(t("21:16", 20), 70000, "read-only load test\n113,000 requests, 0 errors", fontsize=8.5, color=INK, va="top")

a2.axvspan(t("21:17", 41), t("21:27", 4), color=RED, alpha=0.12, lw=0)
a2.scatter([t(h) for h, _ in probes], [v for _, v in probes], s=46, color=[BLUE if v else RED for _, v in probes], zorder=3)
a2.set_yticks([0, 1], ["probe failed", "probe OK"])
a2.set_ylim(-0.35, 1.45)
for when, label in events:
    a2.axvline(when, color=MUTE, lw=0.8, ls=":")
ypos = {0: 1.3, 1: 0.5, 2: 1.3, 3: 0.5}
for i, (when, label) in enumerate(events):
    left = i == 1  # the alarm label sits left of its line so it does not run into "app-down: OK"
    a2.text(when, ypos[i], label + " " if left else " " + label, fontsize=8.5, color=INK, va="center", ha="right" if left else "left")
a2.text(t("21:22", 20), -0.22, "outage 9 min 23 s, alarm after 8 min 6 s", fontsize=8.5, color=RED, ha="center",
        bbox=dict(facecolor="white", edgecolor="none", pad=1.5))
a2.set_xlim(t("21:05"), t("21:45"))
a2.xaxis.set_major_formatter(md.DateFormatter("%H:%M"))
for a in (a1, a2):
    for side in ("top", "right"):
        a.spines[side].set_visible(False)
    a.tick_params(colors=MUTE, labelsize=8.5)
a1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{int(v):,}"))
fig.text(0.01, 0.01, "Drawn from CloudWatch data points (Juega namespace, us-east-2) and the alarm's state history; not a console screenshot.", fontsize=7.5, color=MUTE)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig("showcase/evidence/drill-2026-11-30.png", dpi=170)

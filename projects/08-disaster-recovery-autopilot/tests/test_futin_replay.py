"""Replay FutIn's 2026-12-10 alarms and hold the published evaluation to what the tool really produces."""

from pathlib import Path

from drpilot import cli
from drpilot.model import IncidentStore
from drpilot.render import duration, key_times

ROOT = Path(__file__).resolve().parent.parent
PAYLOADS = sorted((ROOT / "examples" / "futin-2026-12-10").glob("*.json"))
EXPECTED = {"app-down": "25m 00s", "cpu-credits-low": "55m 00s", "backup-missing": "3h 00m 00s"}


def test_futin_alarms_become_three_escalated_incidents(tmp_path):
    args = ["replay", *map(str, PAYLOADS), "--state", str(tmp_path / "state"), "--postmortems", str(tmp_path / "drafts")]
    assert cli.main(args) == 0
    incidents = {i.labels["alertname"]: i for i in IncidentStore(tmp_path / "state").all()}
    assert {name: duration(key_times(i)["impact"]) for name, i in incidents.items()} == EXPECTED
    assert all(i.recovery_state == "no_playbook" and i.finalized for i in incidents.values())
    committed = (ROOT / "postmortems" / "evaluations" / "futin-2026-12-10-drafts").glob("*.md")
    for draft in committed:
        name = next(n for n in EXPECTED if n in draft.name)
        fresh = (tmp_path / "drafts" / f"{incidents[name].id}.md").read_text()
        # the last four characters of an incident id are random; everything else must match the committed draft
        assert fresh.replace(incidents[name].id, draft.stem) == draft.read_text()

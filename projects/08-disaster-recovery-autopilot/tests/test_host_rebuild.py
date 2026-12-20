"""host-rebuild-dev and the Ansible wrapper, with stub `terraform` and `ansible-playbook` binaries.

This checks what would run and how its output is read. scripts/host_drill.py runs the real roles on a container.
"""

import json
import sys
from pathlib import Path

import pytest
import yaml

from drpilot import playbooks as pb

from .helpers import payload
from .test_infra_playbooks import ROOT, healthy_service, responder, stubs  # noqa: F401  (fixtures)

sys.path.insert(0, str(ROOT / "scripts"))
import ansible_recover  # noqa: E402

ANSIBLE = ROOT.parent / "02-aws-terraform-platform" / "ansible"
FACTS = '{"facts": {"snapshot": "orders-20261220T031500Z", "snapshot_created_at": "2026-12-20T03:15:00Z", "rows_orders": 5}}'


def task(name, **host):
    return {"task": {"name": name, "duration": {"start": "2026-12-20T10:00:00.000000Z", "end": "2026-12-20T10:00:02.500000Z"}}, "hosts": {"h": host}}


def report(*tasks, stats=None):
    return {"plays": [{"tasks": list(tasks)}], "stats": {"h": {"ok": 1, "failures": 0, "unreachable": 0}} if stats is None else stats}


@pytest.fixture
def ansible(stubs, tmp_path, monkeypatch):  # noqa: F811
    """A stub ansible-playbook that logs its arguments and prints the given report."""

    def install(content, code=0):
        answer = tmp_path / "report.json"
        answer.write_text(json.dumps(content))
        path = tmp_path / "bin" / "ansible-playbook"
        path.write_text(
            "#!/usr/bin/env python3\nimport os, sys\n"
            "open(os.environ['STUB_LOG'], 'a').write('ansible-playbook ' + ' '.join(sys.argv[1:]) + '\\n')\n"
            f"print(open({str(answer)!r}).read())\nsys.exit({code})\n"
        )
        path.chmod(0o755)

    for name, value in {"TF_STATE_BUCKET": "my-state", "AWS_REGION": "eu-west-1"}.items():
        monkeypatch.setenv(name, value)
    return install


def host_down(environment="dev", **extra):
    return payload("firing", alertname="TargetDown", service="release-tracker", environment=environment, platform="host", **extra)


def test_the_whole_chain_runs_in_order_and_the_facts_reach_the_incident(responder, stubs, ansible, healthy_service, monkeypatch):  # noqa: F811
    ansible(report(task("restore : Restore the newest snapshot that proves itself", changed=True, stdout=f"restored\n{FACTS}")))
    monkeypatch.setenv("SERVICE_URL", healthy_service)
    [iid] = responder.handle_payload(host_down())
    incident = responder.store.get(iid)
    assert (incident.playbook, incident.recovery_state) == ("host-rebuild-dev", "succeeded")
    init, apply, deploy, restore, verify = stubs.read_text().splitlines()
    for call in (init, apply):
        chdir = next(a for a in call.split() if a.startswith("-chdir=")).removeprefix("-chdir=")
        assert (Path(chdir) / "main.tf").is_file(), "the playbook must point at project 02's real environment"
    assert "-backend-config=key=release-tracker/dev-host/terraform.tfstate" in init and "-auto-approve" in apply
    assert [c.split("--tags ")[1] for c in (deploy, restore, verify)] == ["baseline,deploy", "restore", "verify"]
    assert incident.facts["snapshot_created_at"] == "2026-12-20T03:15:00Z"
    assert "changed    2.5s  restore : Restore the newest snapshot" in incident.attempts[0].steps[3].output


def test_a_failed_task_stops_the_rebuild_and_names_itself(responder, stubs, ansible):  # noqa: F811
    ansible(report(task("docker : Install Docker and Compose", failed=True, msg="No package matching 'docker-ce'")), code=2)
    [iid] = responder.handle_payload(host_down())
    incident = responder.store.get(iid)
    assert incident.recovery_state == "failed" and incident.status == "escalated"
    assert "Install Docker and Compose: No package matching" in incident.attempts[0].steps[-1].detail
    assert len(stubs.read_text().splitlines()) == 3, "nothing may be restored onto a server that was not configured"


def test_production_is_never_rebuilt_by_automation(responder, stubs):  # noqa: F811
    [iid] = responder.handle_payload(host_down("prod"))
    assert responder.store.get(iid).recovery_state == "no_playbook"
    assert not stubs.exists()


def test_the_same_alert_without_the_host_label_still_means_fargate():
    labels = host_down()["alerts"][0]["labels"]
    books = pb.load_dir(ROOT / "playbooks")
    assert pb.select(books, labels).name == "host-rebuild-dev"
    labels.pop("platform")
    assert pb.select(books, labels).name == "infra-reapply-dev"


def test_reaching_no_server_is_a_failure_even_though_ansible_exits_0(ansible, capsys):
    ansible({"plays": [], "stats": {}})
    assert ansible_recover.main(["restore"]) == 1
    assert "no server to work on" in capsys.readouterr().err


def test_an_unreachable_server_and_a_missing_report_are_failures(ansible, tmp_path, capsys):
    ansible(report(task("Wait until the server accepts a session", unreachable=True, msg="timed out"), stats={"h": {"unreachable": 1}}), code=4)
    assert ansible_recover.main(["deploy"]) == 1
    assert "timed out" in capsys.readouterr().err
    (tmp_path / "report.json").write_text("ERROR! the playbook could not be found")
    assert ansible_recover.main(["deploy"]) == 1


def test_only_known_tags_are_accepted(ansible, stubs):  # noqa: F811
    assert ansible_recover.main(["restore", "-e", "restore_replace_data=true"]) == 2
    assert ansible_recover.main(["everything"]) == 2
    assert not stubs.exists()


def test_the_wrapper_and_project_02_agree():
    """Tags, the Name tag, the snapshot files and the label that selects the playbook are each written in two places."""
    [play] = yaml.safe_load((ANSIBLE / "recover.yml").read_text())
    assert {t for role in play["roles"] for t in role["tags"]} == ansible_recover.TAGS
    name = yaml.safe_load((ANSIBLE / "inventory" / "aws_ec2.yml").read_text())["filters"]["tag:Name"]
    assert f'"{name}"' in (ANSIBLE.parent / "envs" / "dev-host" / "main.tf").read_text()
    copied = next(t for t in yaml.safe_load((ANSIBLE / "roles" / "app" / "tasks" / "main.yml").read_text()) if "recovery tools" in t["name"])["loop"]
    assert {str(p.relative_to(ROOT)) for p in (ROOT / "recovery").glob("*.py") if p.name != "__main__.py"} <= set(copied)
    assert all((ROOT / f).is_file() for f in copied)
    scrape = yaml.safe_load((ROOT / "observability" / "prometheus-snippet.yml").read_text())["scrape_configs"]
    labels = next(j for j in scrape if j["job_name"] == "release-tracker")["static_configs"][0]["labels"]
    match = pb.load(ROOT / "playbooks" / "host-rebuild-dev.yaml").match
    assert labels["autoremediate"] == "true" and all(labels[k] == match[k] for k in ("environment", "platform"))

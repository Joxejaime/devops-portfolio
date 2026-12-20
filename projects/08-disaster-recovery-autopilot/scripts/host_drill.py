#!/usr/bin/env python3
"""Lose a whole server and let drpilot bring it back: the host-rebuild-dev playbook, run for real on containers.

    python scripts/host_drill.py --out postmortems/drills

What is real: 02's Ansible roles on an empty Ubuntu 24.04, Docker installed from its repository, the image project 01
published and 03 promoted, PostgreSQL, the snapshot and its restore, drpilot's engine, checks and postmortem.
What stands in: the server is a privileged container, `terraform` is a script that starts that container when it is
missing, snapshots are in a Docker volume instead of S3, and the alert is posted by this script instead of by 04's
Alertmanager. So this says nothing about AWS, and its times are not EC2 times.

Needs Docker and 02's ansible/requirements.txt and requirements.yml. Takes several minutes.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT))

from drpilot import playbooks as pb  # noqa: E402
from drpilot.engine import Responder, synthetic_alert  # noqa: E402
from drpilot.model import IncidentStore, utcnow  # noqa: E402
from drpilot.render import data_loss_window, objective_checks  # noqa: E402

ANSIBLE_DIR = PROJECT.parent / "02-aws-terraform-platform" / "ansible"
HOST, VOLUME, IMAGE = "release-tracker-drill-host", "release-tracker-drill-snapshots", "release-tracker-drill-host"
KEPT, LOST = 5, 2

# Like Terraform with a server that is gone: `apply` creates it, and changes nothing when it is there.
TERRAFORM = f"""#!/bin/sh
case " $* " in
  *" apply "*)
    if docker container inspect {HOST} >/dev/null 2>&1; then echo "no changes"; exit 0; fi
    docker run --detach --name {HOST} --privileged --cgroupns=private --tmpfs /run --tmpfs /tmp \\
      --volume /var/lib/docker --volume /var/lib/containerd --volume {VOLUME}:/snapshots {IMAGE} >/dev/null &&
    echo "stand-in for terraform: created a new server (container)" ;;
  *) echo "stand-in for terraform: nothing to do" ;;
esac
"""


def sh(*argv: str, check: bool = True) -> str:
    proc = subprocess.run(argv, capture_output=True, text=True, check=False)
    if check and proc.returncode != 0:
        raise RuntimeError(f"{' '.join(argv[:4])}... exited {proc.returncode}: {(proc.stdout + proc.stderr)[-1500:]}")
    return proc.stdout.strip()


def on_host(command: str) -> str:
    return sh("docker", "exec", HOST, "bash", "-c", command)


def service_url() -> str:
    return f"http://{sh('docker', 'container', 'inspect', '--format', '{{.NetworkSettings.Networks.bridge.IPAddress}}', HOST)}:8080"


def healthy(url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{url}/healthz", timeout=2) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError):
        return False


def order(sku: str) -> None:
    body = json.dumps({"sku": sku, "qty": 2, "price_cents": 500})
    on_host(f"curl -fsS -X POST -H 'Content-Type: application/json' -d '{body}' http://127.0.0.1:8090/orders")


def orders() -> int:
    return json.loads(on_host("curl -fsS http://127.0.0.1:8090/orders/count"))["orders"]


def clean() -> None:
    sh("docker", "rm", "--force", "--volumes", HOST, check=False)
    sh("docker", "volume", "rm", "--force", VOLUME, check=False)


def machine_id() -> str:
    return sh("docker", "container", "inspect", "--format", "{{.Id}}", HOST)


def drill(out: Path, work: Path) -> bool:
    fake = work / "bin" / "terraform"
    fake.parent.mkdir()
    fake.write_text(TERRAFORM)
    fake.chmod(0o755)
    os.environ.update(
        PATH=f"{fake.parent}{os.pathsep}{os.environ['PATH']}",
        ANSIBLE_INVENTORY=str(ANSIBLE_DIR / "inventory" / "container.yml"),
        ANSIBLE_CONFIG=str(ANSIBLE_DIR / "ansible.cfg"),
        TF_STATE_BUCKET="stand-in",
        AWS_REGION="stand-in",
    )

    print("1. a first server, with orders and one snapshot", flush=True)
    sh("docker", "build", "--quiet", "--tag", IMAGE, str(ANSIBLE_DIR / "molecule" / "default"))
    sh(str(fake), "apply")
    first = machine_id()
    sh("ansible-playbook", str(ANSIBLE_DIR / "recover.yml"), "--tags", "baseline,deploy", "--extra-vars", "app_init_schema=true")
    for n in range(KEPT):
        order(f"kept-{n}")
    on_host("cd /opt/release-tracker && docker compose run --rm -T recovery snapshot")
    for n in range(LOST):
        order(f"after-snapshot-{n}")
    url = service_url()
    if not healthy(url) or orders() != KEPT + LOST:
        raise RuntimeError("the first server is not serving, so there is nothing to lose")

    print("2. the server is gone", flush=True)
    sh("docker", "rm", "--force", "--volumes", HOST)
    started = utcnow()
    if healthy(url):
        raise RuntimeError("the service still answers after its server was removed")

    print("3. the alert reaches drpilot", flush=True)
    labels = {"service": "release-tracker", "severity": "page", "environment": "dev", "platform": "host", "autoremediate": "true"}
    notes = {
        "summary": "The application server is not being scraped (host drill)",
        "description": "Disaster-recovery drill: the whole server was deliberately removed, with its disk.",
        "runbook": "docs/runbooks/host-lost.md",
    }
    os.environ["SERVICE_URL"] = url  # Docker gives the new container the freed address, as an Elastic IP would
    responder = Responder(IncidentStore(work / "incidents"), pb.load_dir(PROJECT / "playbooks"), out, run_async=False)
    clock = time.monotonic()
    [iid] = responder.handle_payload(synthetic_alert("TargetDown", "firing", labels, notes, started))
    took = time.monotonic() - clock
    incident = responder.store.get(iid)
    for attempt in incident.attempts:
        for step in attempt.steps:
            print(f"   {'ok' if step.ok else 'FAILED':<7}{step.seconds:7.1f}s  {step.name}" + ("" if step.ok else f"\n{step.detail}\n{step.output}"))
    if incident.recovery_state != "succeeded":
        print(f"recovery {incident.recovery_state}\nHOST DRILL FAILED")
        return False
    responder.handle_payload(synthetic_alert("TargetDown", "resolved", labels, notes, started, utcnow()))
    incident = responder.store.get(iid)

    print("4. what came back", flush=True)
    count, objectives = orders(), objective_checks(incident)
    facts = {
        "a different server": machine_id() != first,
        f"the {KEPT} orders of the snapshot, without the {LOST} written after it": count == KEPT,
        "drpilot measured the data loss": data_loss_window(incident) is not None,
        "a postmortem draft was written": bool(incident.postmortem_path) and Path(incident.postmortem_path).is_file(),
        "RTO and RPO met": bool(objectives) and all(o[3] == "met" for o in objectives),
    }
    for name, ok in facts.items():
        print(f"   {'PASS' if ok else 'FAIL'}  {name}")
    print(f"   orders: {count}; recovery took {took:.0f}s; postmortem {incident.postmortem_path}")
    passed = all(facts.values())
    print("HOST DRILL PASSED" if passed else "HOST DRILL FAILED")
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=PROJECT / "state" / "host-drill")
    args = parser.parse_args()
    clean()
    try:
        with tempfile.TemporaryDirectory(prefix="host-drill-") as work:
            return 0 if drill(args.out, Path(work)) else 1
    except RuntimeError as err:
        print(f"HOST DRILL FAILED: {err}", file=sys.stderr)
        return 1
    finally:
        clean()


if __name__ == "__main__":
    sys.exit(main())

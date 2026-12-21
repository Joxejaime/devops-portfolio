#!/usr/bin/env python3
"""Run project 02's recover.yml for some tags, and report it the way drpilot's postmortem needs.

    python scripts/ansible_recover.py baseline,deploy
    python scripts/ansible_recover.py restore

Ansible's own output is too long for a postmortem. This prints one line per task (result, seconds, name), the reason
for any failure, and the facts a restore measured. It also fails when Ansible reached no server at all, which Ansible
itself reports as success. The inventory is 02's default (AWS) unless ANSIBLE_INVENTORY names another.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ANSIBLE_DIR = Path(__file__).resolve().parents[2] / "02-aws-terraform-platform" / "ansible"
TAGS = {"baseline", "deploy", "restore", "verify"}


def result_of(host: dict) -> str:
    if host.get("unreachable"):
        return "UNREACHABLE"
    if host.get("failed"):
        return "FAILED"
    if host.get("skipped"):
        return "skipped"
    return "changed" if host.get("changed") else "ok"


def seconds(task: dict) -> float:
    spent = task.get("duration", {})
    try:
        return (datetime.fromisoformat(spent["end"]) - datetime.fromisoformat(spent["start"])).total_seconds()
    except (KeyError, ValueError, TypeError):
        return 0.0


def facts_in(stdout: object) -> dict:
    """The {"facts": {...}} line that project 08's own recovery commands end with."""
    for line in reversed(str(stdout or "").strip().splitlines()):
        if line.startswith('{"facts"'):
            try:
                return json.loads(line)["facts"]
            except ValueError:
                return {}
    return {}


def why(host: dict) -> str:
    detail = host.get("stderr") or host.get("msg") or host.get("stdout") or "no reason given"
    return " ".join(str(detail).split())[-300:]


def summarise(report: dict) -> tuple[list[str], dict, str | None]:
    """(lines for the postmortem, facts, the problem or None)."""
    lines, facts, problem = [], {}, None
    for play in report.get("plays", []):
        for task in play.get("tasks", []):
            name = task.get("task", {}).get("name", "?")
            for host in task.get("hosts", {}).values():
                result = result_of(host)
                if result != "skipped":
                    lines.append(f"{result:<8}{seconds(task.get('task', {})):6.1f}s  {name}")
                if result in ("FAILED", "UNREACHABLE"):
                    problem = f"{name}: {why(host)}"
                facts |= facts_in(host.get("stdout"))
    stats = report.get("stats", {})
    if not stats:
        problem = problem or "Ansible found no server to work on (is it running, and does its Name tag match the inventory?)"
    elif problem is None and any(s.get("failures") or s.get("unreachable") for s in stats.values()):
        problem = "Ansible reported a failure"
    return lines, facts, problem


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not set(argv[0].split(",")) <= TAGS:
        print(f"usage: ansible_recover.py <tags>, from {', '.join(sorted(TAGS))}", file=sys.stderr)
        return 2
    env = {
        **os.environ,
        "ANSIBLE_CONFIG": str(ANSIBLE_DIR / "ansible.cfg"),
        "ANSIBLE_STDOUT_CALLBACK": "ansible.posix.json",  # holds each task's start and end already
        "ANSIBLE_CALLBACKS_ENABLED": "ansible.posix.json",  # not ansible.cfg's profile_tasks, which would print into the JSON
        "ANSIBLE_NOCOLOR": "1",
    }
    try:
        proc = subprocess.run(["ansible-playbook", "recover.yml", "--tags", argv[0]], cwd=ANSIBLE_DIR, env=env, capture_output=True, text=True, check=False)
    except OSError as err:
        print(f"ansible-playbook did not start: {err}", file=sys.stderr)
        return 1
    try:
        report = json.loads(proc.stdout[proc.stdout.index("{") :])
    except ValueError:
        print((proc.stdout + proc.stderr)[-1500:])
        print(f"ansible-playbook exited {proc.returncode} without a report", file=sys.stderr)
        return 1
    lines, facts, problem = summarise(report)
    print("\n".join(lines))
    if problem or proc.returncode:
        print(problem or f"ansible-playbook exited {proc.returncode}", file=sys.stderr)
        return 1
    print(json.dumps({"facts": facts}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

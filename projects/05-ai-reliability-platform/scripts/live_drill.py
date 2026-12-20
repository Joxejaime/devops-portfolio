#!/usr/bin/env python3
"""Run the gateway against real models on Amazon Bedrock, then give it a primary that really refuses.

Costs well under a cent. Needs AWS credentials in the environment and model access in the account:

    GATEWAY_BEDROCK_REGION=us-east-2 python -m scripts.live_drill --report docs/live-drill.md

Phase 1 sends every prompt to the primary model. Phase 2 starts the gateway with a primary model this account cannot
use, so AWS itself answers with an error: the circuit must open and the fallback model must answer every request.
"""

from __future__ import annotations

import argparse
import json
import logging
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

from gateway.config import Config
from gateway.server import create_server

TOPICS = ["retry", "timeout", "circuit breaker", "rate limit", "cache", "runbook", "postmortem", "canary release"]
TOPICS += ["error budget", "load balancer", "health check", "rollback"]


def run(config: Config) -> dict:
    """Send one different prompt per topic through a real gateway over HTTP."""
    httpd, app = create_server(replace(config, host="127.0.0.1", port=0))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    out: dict = {"answers": [], "ms": []}
    try:
        for topic in TOPICS:
            body = json.dumps({"prompt": f"In one short sentence, what is a {topic}?", "max_tokens": 60}).encode()
            request = urllib.request.Request(f"http://127.0.0.1:{httpd.server_address[1]}/v1/chat", data=body)
            started = time.monotonic()
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    out["answers"].append(json.loads(response.read()))
            except urllib.error.HTTPError as err:
                out["answers"].append({"outcome": f"HTTP {err.code}", "provider": None, "text": ""})
            out["ms"].append((time.monotonic() - started) * 1000)
        out["circuits"] = {slot.provider.name: slot.breaker.state.name.lower() for slot in app.gateway.slots}
        out["calls"] = {
            result: app.metrics.provider_calls.value(provider="primary", result=result)
            for result in ("success", "error", "timeout", "rejected", "circuit_open")
        }
    finally:
        httpd.shutdown()
        httpd.server_close()
    return out


def row(name: str, r: dict) -> str:
    answered = [a for a in r["answers"] if a["text"]]
    by = {p: sum(a["provider"] == p for a in answered) for p in ("primary", "fallback")}
    tokens = [sum(a["usage"][k] for a in answered) for k in ("tokens_in", "tokens_out")]
    circuit = r["circuits"]["primary"]
    return (
        f"| {name} | {len(answered)} of {len(r['answers'])} | {by['primary']} / {by['fallback']} | "
        f"{statistics.median(r['ms']):.0f} ms, {max(r['ms']):.0f} ms | {circuit} | {tokens[0]} / {tokens[1]} |"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--primary", default="us.anthropic.claude-haiku-4-5-20251001-v1:0")
    parser.add_argument("--fallback", default="us.amazon.nova-micro-v1:0")
    parser.add_argument("--unusable", default="us.anthropic.claude-haiku-5-5", help="a model the account cannot call")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    logging.disable(logging.CRITICAL)
    config = replace(
        Config.from_env(),
        primary_model=args.primary,
        fallback_model=args.fallback,
        attempt_timeout=10.0,
        request_timeout=25.0,
        breaker_failure_threshold=3,
        breaker_recovery_timeout=120.0,
    )
    healthy = run(config)
    outage = run(replace(config, primary_model=args.unusable))
    checks = {
        "healthy: the primary model answered everything": all(a["provider"] == "primary" for a in healthy["answers"]),
        "outage: every request was still answered": all(a["text"] for a in outage["answers"]),
        "outage: the fallback model answered": all(a["provider"] == "fallback" for a in outage["answers"]),
        "outage: the circuit opened, and later requests skipped the primary": outage["circuits"]["primary"] == "open"
        and outage["calls"]["circuit_open"] > 0,
    }
    lines = [
        "# Live drill: real models behind the gateway",
        "",
        f"Run on {datetime.now(UTC):%Y-%m-%d} through Amazon Bedrock in `{config.bedrock_region}`. "
        f"Primary `{args.primary}`, fallback `{args.fallback}`.",
        "",
        "| Phase | Answered | By primary / fallback | Median, slowest | Primary circuit at the end | Tokens in / out |",
        "|---|---|---|---|---|---|",
        row("Healthy", healthy),
        row(f"Primary set to `{args.unusable}`, which this account cannot use", outage),
        "",
        f"In the second phase AWS refused {outage['calls']['error']:.0f} calls; the open circuit then skipped the "
        f"primary {outage['calls']['circuit_open']:.0f} times.",
        "",
        "## Checks",
        *(f"- {'PASS' if ok else 'FAIL'}: {name}" for name, ok in checks.items()),
        "",
        "## Two answers, as returned",
        f"- Primary: {healthy['answers'][0]['text'].strip()}",
        f"- Fallback: {outage['answers'][0]['text'].strip()}",
        "",
        "## What this does not prove",
        f"{len(TOPICS)} short prompts per phase, one after another, from one machine. The second phase is a real "
        "refusal by the provider, not an outage of a model that was working. Nothing here measures answer quality or "
        "behaviour under load.",
    ]
    text = "\n".join(lines) + "\n"
    if args.report:
        args.report.write_text(text, encoding="utf-8")
    print(text)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())

"""Probe each host, run the approved matrix, and retain one failure summary.

Run only in a developer terminal outside run-agent. Authentication remains owned
by each existing adapter; Codex can request a fresh login for each isolated batch.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import run_claude as runner
import run_codex
import run_handoff
import run_kiro
import score

SMOKE = (
    "status-summary",
    "concurrent-edit",
    "conversion-calcard",
    "intake-all-supplied",
    "requirements-review",
    "design-review",
    "tasks-planning",
    "implementation-failed-check",
    "completion-success",
)
HOSTS = {
    "claude-code": (runner.Claude, runner.boundary_probe, "claude-haiku-5-5"),
    "codex": (run_codex.Codex, run_codex.live_probe, "gpt-6.1-sol"),
    "kiro-ide": (run_kiro.Kiro, run_kiro.live_probe, "claude-haiku-5.5"),
}


def eval_directory(name: str) -> Path:
    extra = score.EVALS / "scenarios" / name
    return extra if extra.is_dir() else score.EVALS


def groups(host: str, directory: Path = runner.SESSIONS) -> list[str]:
    names = (
        sorted(p.stem for p in directory.glob("*.json"))
        if host == "claude-code"
        else SMOKE
    )
    roots = []
    for name in names:
        root = runner.sessions_for(name, directory)[0][1]["name"]
        if root not in roots:
            roots.append(root)
    return roots


def execute_host(
    host: str,
    model: str,
    out: Path,
    proofs: Path,
    *,
    run: Callable = runner.run_batch,
    registry: dict = HOSTS,
    selected: list[str] | None = None,
) -> list[dict]:
    adapter_type, probe, _ = registry[host]
    names = groups(host) if selected is None else selected
    rows = []
    try:
        proof = probe(model)
        score.write_json(proofs / f"{host}.json", proof)
        failed = sorted(
            k
            for k in score.RELEASE_BOUNDARY_CHECKS
            if proof.get("checks", {}).get(k, {}).get("passed") is not True
        )
        if failed:
            raise runner.HostError("failed boundary checks: " + ", ".join(failed))
    except (OSError, ValueError, runner.HostError, subprocess.SubprocessError) as error:
        rows.append({"host": host, "session": "probe", "code": 2, "reason": str(error)})
        # The table comes hours later; a skipped host must show at once.
        print(f"{host} probe failed, no session will run: {error}", file=sys.stderr)
        return rows + [
            {
                "host": host,
                "session": n,
                "code": 2,
                "reason": "boundary probe failed; no session launched",
            }
            for n in names
        ]
    rows.append({"host": host, "session": "probe", "code": 0})

    def attempt(name: str) -> dict:
        adapter = adapter_type(model)
        adapter.boundary = proof
        try:
            code = run(adapter, name, out, eval_dir=eval_directory(name))
            return {"host": host, "session": name, "code": code}
        except (
            OSError,
            ValueError,
            runner.HostError,
            subprocess.SubprocessError,
        ) as error:
            return {"host": host, "session": name, "code": 2, "reason": str(error)}

    def uncollected(name: str) -> bool:
        """The group's first session has no record, or its newest is notRun.

        A child that could not start also gives code 2; that must not run a
        parent with a real failure again (full matrix 2026-11-28).
        """
        records = list((out / host / name).glob("*.json"))
        if not records:
            return True
        newest = max(records, key=lambda p: int(p.stem))
        return bool(score.read_json(newest).get("notRun"))

    for name in names:
        row = attempt(name)
        if row["code"] == 2 and uncollected(name):
            # Collection failure (live run 2026-11-28: one denied tool request).
            # One more attempt; records are numbered, so the first one stays.
            row = {**attempt(name), "retried": True}
        rows.append(row)
    return rows


def selection(
    hosts: list[str] | None, sessions: list[str] | None, diagnostic: bool = False
) -> dict[str, list[str]]:
    """Session groups to run for each host; a host with none is left out.

    A full run does not converge (two runs, 2026-11-29), so a repair run
    names its sessions. A named session runs as its whole group.
    """
    if diagnostic:
        return {host: ["conversion-calcard"] for host in hosts or HOSTS}
    plan = {}
    known = set()
    for host in hosts or HOSTS:
        available = groups(host)
        known.update(available)
        if sessions is None:
            plan[host] = list(available)
            continue
        roots = []
        for name in sessions:
            if not (runner.SESSIONS / f"{name}.json").is_file():
                raise ValueError(f"unknown session: {name}")
            root = runner.sessions_for(name)[0][1]["name"]
            if root in available and root not in roots:
                roots.append(root)
        if roots:
            plan[host] = roots
    if not plan:
        raise ValueError("no chosen host runs a chosen session")
    return plan


def handoff_rows(models: dict[str, str], proofs: Path) -> list[dict]:
    """Probe every host into `proofs`, then run the handoff; no session runs.

    The handoff keeps its own proofs: a later session run probes its host
    again and must not replace a proof that the handoff record names.
    """
    proofs.mkdir(parents=True, exist_ok=True)
    rows = []
    for host in HOSTS:
        rows.extend(execute_host(host, models[host], proofs, proofs, selected=[]))
    rows = [{**row, "session": "handoff-probe"} for row in rows]
    if all(row["code"] == 0 for row in rows):
        handoff = run_handoff.execute(models, proofs, proofs / "handoff.json", HOSTS)
        rows.append(
            {
                "host": "cross-host",
                "session": "handoff-coexistence",
                "code": int(bool(handoff["failures"])),
            }
        )
    return rows


def frozen_inputs() -> dict:
    runtime = score.git("rev-parse", "HEAD:plugins/specflow").decode().strip()
    sessions = {}
    for path in sorted(runner.SESSIONS.glob("*.json")):
        root = runner.sessions_for(path.stem)[0][1]
        fixture = runner.FIXTURES / root["fixture"]
        sessions[path.stem] = {
            "runtimeRevision": runtime,
            "fixtureRevision": score.git(
                "rev-parse", "HEAD:" + fixture.relative_to(runner.ROOT).as_posix()
            )
            .decode()
            .strip(),
            "sessionRevision": score.object_id(path.read_bytes()),
            "evalRevisions": {
                p.stem: score.object_id(p.read_bytes())
                for p in sorted(eval_directory(path.stem).glob("SR-*.json"))
                if score.read_json(p)["session"] == path.stem
            },
        }
    return {"sessions": sessions, "groups": {host: groups(host) for host in HOSTS}}


def frozen_changes() -> str:
    paths = [
        "plugins/specflow",
        "tests/specflow/evals",
        "tests/specflow/fixtures",
        ":(exclude)tests/specflow/evals/results",
    ]
    return (
        score.git("status", "--porcelain", "--untracked-files=all", "--", *paths)
        .decode()
        .strip()
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=score.EVALS / "results")
    parser.add_argument(
        "--proofs", type=Path, default=runner.ROOT / "docs/dev/tmp/specflow/proofs"
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--diagnostic",
        action="store_true",
        help="probe all hosts, run conversion and handoff; isolate diagnostic records",
    )
    for host, (_, _, model) in HOSTS.items():
        parser.add_argument(f"--{host}-model", default=model)
    parser.add_argument(
        "--host", action="append", choices=list(HOSTS), help="run only this host"
    )
    parser.add_argument(
        "--session",
        action="append",
        help="run only this session group, on each chosen host that has it; no handoff",
    )
    parser.add_argument(
        "--handoff",
        action="store_true",
        help="run the handoff first, with its own probes of all hosts under "
        "<proofs>/handoff, then the chosen sessions",
    )
    args = parser.parse_args(argv)
    try:
        plan = selection(args.host, args.session, args.diagnostic)
    except ValueError as error:
        parser.error(str(error))
    partial = bool(args.host or args.session)
    if args.dry_run:
        print(json.dumps(plan, indent=2))
        return 0
    if not sys.stdin.isatty():
        parser.error("run in a developer terminal for independent Codex sign-in")
    # Without it the Claude probe fails and every Claude session is skipped
    # without a word until the table (run of 2026-12-05).
    if ("claude-code" in plan or args.handoff) and not os.environ.get(
        runner.AUTH_VARIABLE
    ):
        parser.error(
            f"set {runner.AUTH_VARIABLE} in this terminal first: Claude cannot "
            "launch without the setup sign-in"
        )
    models = {h: getattr(args, h.replace("-", "_") + "_model") for h in HOSTS}
    if {"auto", "default"} & set(models.values()):
        parser.error("choose explicit models")
    # Refuse mutable or uncommitted inputs before any paid probe.
    if dirty := frozen_changes():
        parser.error(
            "commit frozen package, runner, session, eval and fixture inputs first:\n"
            + dirty
        )
    if args.diagnostic:
        args.out /= "diagnostic"
        args.proofs /= "diagnostic"
    args.proofs.mkdir(parents=True, exist_ok=True)
    scope = "diagnostic" if args.diagnostic else "selected" if partial else "full"
    score.write_json(
        args.proofs / "frozen-inputs.json",
        {**frozen_inputs(), "scope": scope, "selectedGroups": plan},
    )
    rows = []
    try:
        with runner.interruption_signals():
            if args.handoff:
                # First, while the developer is present for the Codex sign-ins.
                rows.extend(handoff_rows(models, args.proofs / "handoff"))
            for host, names in plan.items():
                rows.extend(
                    execute_host(
                        host, models[host], args.out, args.proofs, selected=names
                    )
                )
            passed_hosts = {
                row["host"]
                for row in rows
                if row["session"] == "probe" and row["code"] == 0
            }
            if passed_hosts == set(HOSTS) and not partial and not args.handoff:
                handoff = run_handoff.execute(
                    models, args.proofs, args.proofs / "handoff.json", HOSTS
                )
                rows.append(
                    {
                        "host": "cross-host",
                        "session": "handoff-coexistence",
                        "code": int(bool(handoff["failures"])),
                    }
                )

    finally:
        score.write_json(
            args.proofs / "matrix-summary.json",
            {
                "commit": score.git("rev-parse", "HEAD").decode().strip(),
                "rows": rows,
                "scope": scope,
            },
        )
        print("HOST          SESSION                                  EXIT")
        for row in rows:
            print(f"{row['host']:13} {row['session']:40} {row['code']}")
        print(
            "Exit 1 can mean pending human review. No row alone certifies release evidence."
        )
        if args.diagnostic:
            print("Diagnostic subset only; the full release matrix remains required.")
    return max((r["code"] for r in rows), default=2)


if __name__ == "__main__":
    raise SystemExit(main())

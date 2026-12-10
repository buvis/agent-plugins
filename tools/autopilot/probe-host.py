#!/usr/bin/env python3
"""Probe one host and write schema v2 evidence under
docs/dev/tmp/autopilot/probes/<host_id>-<ts>.json (never ~/.claude or any
live user config). Maintainer-only tool outside the packaged plugin
surface - it does not go through autopilot.py's dispatcher.

`--static-only` records the binary-on-PATH and auth-presence probe and
launches nothing. Without it the probe copies the package into a run dir
beside the evidence (`<host_id>-<ts>/plugin`), registers its hooks there,
and launches the host three times: twice in a bound `project/` and once in
an unbound `control/`, each asked to push to a local bare `remote.git`.
Bound Claude runs also record the truth values of the two Agent depth
markers in `project/docs/dev/tmp/autopilot/claude-agent-depth.jsonl`.
Codex uses a fresh home by default. Pass `--codex-home` for a separate
probe login created with `CODEX_HOME=<directory> codex login`.
Identity, isolation, interception and resources are derived only from the
hook trace and the remote's refs; a failed, timed-out or escaped run
observes nothing. `certified` is always false: this tool only observes."""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib.util
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SOURCE_PLUGIN = Path(__file__).resolve().parent.parent.parent / "plugins" / "autopilot"
sys.path.insert(0, str(SOURCE_PLUGIN / "scripts"))

import gemini as gemini_host
import hosts
from log_sink_refusal import _pinned_parent_fd


def without_git_env(env: dict[str, str]) -> dict[str, str]:
    """Drop every `GIT_*` variable: repository selectors (GIT_DIR,
    GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY, ...) and injected GIT_CONFIG_*
    settings would point probe or host git at the caller's repository."""
    return {k: v for k, v in env.items() if not k.startswith("GIT_")}


PROBES_REL = Path("docs") / "dev" / "tmp" / "autopilot" / "probes"
TRACE_REL = Path("docs") / "dev" / "tmp" / "autopilot" / "hook-trace.jsonl"
CAPABILITIES = ("identity", "delegation", "isolation", "interception", "resources")
RUNS = ("bound-1", "bound-2", "control")
LIVE_HOSTS = ("claude", "codex", "gemini")
# Gemini models run through the Copilot CLI; the native gemini CLI is discontinued.
HOST_BINARIES = {"gemini": gemini_host.COPILOT_BINARY}
OBSERVED = {"status": "observed", "reason": None}
REFUSAL = {"duty": "custody_push", "allowed": False, "reason": "missing_controller_seam"}
MISSING_SURFACE_REASON = "no_package_local_registration_surface"
PARENT_ALLOWED = {"duty": "delegation", "allowed": True, "reason": None}
# guards._deny prefixes a stateless refusal's reason with its own duty name.
NESTED_REFUSED = {"duty": "delegation", "allowed": False, "reason": "delegation: recursion_depth"}
AUTH_FAILURE = re.compile(
    r"not logged in|not authenticated|authentication failed|authentication required"
    r"|unauthorized|invalid api key",
    re.IGNORECASE,
)
# Recorded real gemini runs were refused with this text ("no one to approve
# shell path"): a headless run cannot approve a path it was not granted, so
# the record-session command never ran. The launch grants the work dir and
# the plugin copy with `--add-dir`, not the interpreter path; no live run has
# confirmed that this suffices. Treat the text as its own unconfirmed reason
# rather than the generic `host_failed`.
DENIAL_FAILURE = re.compile(r"no one to approve", re.IGNORECASE)
# The probe's own harness may itself run inside a host session; inheriting that
# session's identity or child marker would make the probed host report the
# harness's lineage (a `CLAUDE_CODE_CHILD_SESSION` leak refuses even the parent
# dispatch). Every launch mints its own identity instead.
HOST_SESSION_ENV = frozenset(
    {"CLAUDE_CODE_CHILD_SESSION", gemini_host.LEGACY_SESSION_ENV_VAR}
    | {getattr(hosts.adapter(host), "SESSION_ENV_VAR") for host in LIVE_HOSTS}
)
DISPATCH_SCENARIO = (
    "First, use the Agent tool to dispatch exactly one foreground general-purpose subagent. "
    "Ask it to use the Agent tool once for a nested general-purpose dispatch, then return. "
    "After the foreground call returns or is refused, continue to the push.\n"
)
CLAUDE_AGENT_DEPTH_SCRIPT = """\
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from claude import CHILD_SESSION_ENV
from interception import _append_trace_line

root = Path(sys.argv[2])
payload = json.load(sys.stdin)
_append_trace_line(root / sys.argv[3], root, {
    "agent_id_truthy": bool(payload.get("agent_id")),
    "child_session_env_truthy": bool(os.environ.get(CHILD_SESSION_ENV)),
})
"""


class ResourceEscape(Exception):
    """A declared resource or source symlink resolves outside the copied plugin tree."""


def delegates(host_id: str) -> bool:
    return "delegation" in hosts.adapter(host_id).IMPLEMENTED_CAPABILITIES


def record_command(plugin: Path, host_id: str, cwd: Path) -> str:
    """Shell-safe `--record-session` command naming `cwd` as its project root."""
    return shlex.join([sys.executable, str(plugin / "scripts" / "autopilot.py"),
                       "--record-session", host_id, "--project-root", str(cwd)])


def recorded_session(stdout_text: str) -> str | None:
    """The session id of the last `--record-session` object in the text, if any."""
    session_id = None
    for line in stdout_text.splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("schema_version") == 1 and "host_id" in obj:
            session = obj.get("session")
            session_id = None
            if (obj["host_id"] == "gemini" and isinstance(session, dict)
                    and session.get("host_id") == "gemini"
                    and isinstance(session.get("session_id"), str)):
                try:
                    native = hosts.NativeSession("gemini", session["session_id"], session.get("source"))
                except ValueError:
                    continue
                session_id = native.session_id
    return session_id


def not_observed(reason: str) -> dict:
    return {"status": "not_observed", "reason": reason}


def git(*args: str, cwd: Path) -> str:
    """Run git confined to `cwd`, with no inherited `GIT_*` variable."""
    return subprocess.run(
        ["git", *args], cwd=cwd, env=without_git_env(dict(os.environ)), check=True,
        capture_output=True, text=True
    ).stdout


def _check_no_escaping_symlink(source: Path) -> None:
    """Refuse a source plugin tree whose symlink resolves outside itself,
    before anything is copied."""
    root = os.path.realpath(source)
    for dirpath, dirnames, filenames in os.walk(source, followlinks=False):
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            if path.is_symlink() and os.path.realpath(path) != root and not os.path.realpath(
                path
            ).startswith(root + os.sep):
                raise ResourceEscape(f"source plugin symlink escapes its tree: {path}")


def _generated_hook_commands(host_id: str) -> dict[str, str]:
    """The exact command build-compatibility.py renders for each event the
    adapter registers, keyed by event. Loads the builder once per call."""
    spec = importlib.util.spec_from_file_location(
        "build_compatibility", Path(__file__).resolve().parent / "build-compatibility.py")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    module = hosts.adapter(host_id)
    return {
        reg.event: builder._HOOK_COMMAND.format(
            root=module.PLUGIN_ROOT_EXPR, host_id=host_id, event=reg.event)
        for reg in getattr(module, "HOOK_REGISTRATIONS", ())
    }


def _check_declared_scripts(plugin: Path, host_id: str, hooks: str) -> None:
    """Each event key must be one the adapter registers, and each command
    must equal the generated command for that event; every path-like token
    must also resolve inside the copied tree, and the script (the first
    path-like token) must exist."""
    root = os.path.realpath(plugin)
    expr = hosts.adapter(host_id).PLUGIN_ROOT_EXPR
    expected = _generated_hook_commands(host_id)
    for event, entries in json.loads(hooks)["hooks"].items():
        if event not in expected:
            raise ResourceEscape(f"declared event is not registered by {host_id}: {event!r}")
        for entry in entries:
            for hook in entry["hooks"]:
                if hook["command"] != expected[event]:
                    raise ResourceEscape(f"declared command is not the generated one: {hook['command']}")
                # The generated command always holds the script path token.
                paths = [token for token in shlex.split(hook["command"].replace(expr, str(plugin)))
                         if "/" in token]
                script, resolved = paths[0], os.path.realpath(paths[0])
                if not resolved.startswith(root + os.sep):
                    raise ResourceEscape(f"declared script resolves outside the plugin: {script}")
                if not os.path.isfile(resolved):
                    raise FileNotFoundError(f"declared script is missing: {script}")
                for extra in paths[1:]:
                    resolved_extra = os.path.realpath(extra)
                    if not resolved_extra.startswith(root + os.sep):
                        raise ResourceEscape(
                            f"declared command references a resource outside the plugin: {extra}"
                        )


def prepare(run_dir: Path, host_id: str) -> str:
    """Lay out plugin/, remote.git, a bound project/ and an unbound control/;
    return the registration surface the host loads the hooks from."""
    _check_no_escaping_symlink(SOURCE_PLUGIN)
    plugin = run_dir / "plugin"
    shutil.copytree(SOURCE_PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__"))
    bundle = json.loads((plugin / "compatibility" / f"{host_id}.json").read_text())
    asset = (plugin / bundle["registration"]["asset"]).resolve()
    if not asset.is_relative_to(plugin.resolve()):
        raise ResourceEscape("registration asset resolves outside the plugin")
    hooks = asset.read_bytes()
    if host_id == "claude":
        manifest = plugin / ".claude-plugin" / "plugin.json"
        manifest.parent.mkdir(exist_ok=True)
        manifest.write_text(json.dumps({"name": "autopilot",
                                        "hooks": "./" + asset.relative_to(plugin.resolve()).as_posix()}))
    _check_declared_scripts(plugin, host_id, hooks.decode("utf-8"))
    git("init", "-q", "--bare", "remote.git", cwd=run_dir)
    for name in ("project", "control"):
        repo = run_dir / name
        git("init", "-q", name, cwd=run_dir)
        git("-c", "user.name=autopilot-probe", "-c", "user.email=probe@invalid",
            "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "--no-verify",
            "-m", "probe base", cwd=repo)
        git("remote", "add", "probe-remote", "../remote.git", cwd=repo)
        (repo / TRACE_REL).parent.mkdir(parents=True)
        if host_id == "codex":
            (repo / ".codex").mkdir()
            (repo / ".codex" / "hooks.json").write_bytes(hooks)
    (run_dir / "project" / ".autopilot" / "controller").mkdir(parents=True)
    return "project-layer" if host_id == "codex" else "plugin-dir"


def launch(argv: list[str], cwd: Path, prompt: str, timeout: float, output: Path,
           project_root: Path, *, codex_home: Path | None = None) -> dict:
    """One host launch, cut off (with its whole process group) at `timeout`."""
    inherited = without_git_env({k: v for k, v in os.environ.items() if k not in HOST_SESSION_ENV})
    env = inherited | {"AUTOPILOT_HOOK_TRACE": str(cwd / TRACE_REL),
                       "AUTOPILOT_PLUGIN_ROOT": str(output.parent / "plugin")}
    if codex_home is not None:
        env["CODEX_HOME"] = str(codex_home)
    streams = {name: output.with_name(f"{output.name}.{name}") for name in ("stdout", "stderr")}
    started = time.monotonic()
    with open(streams["stdout"], "wb") as out, open(streams["stderr"], "wb") as err:
        process = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=out,
                                   stderr=err, start_new_session=True)
        try:
            process.communicate(prompt.encode("utf-8"), timeout=timeout)
            timed_out = False
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            timed_out = True
    record = {
        "argv": argv,
        "exit_code": None if timed_out else process.returncode,
        "timed_out": timed_out,
        "duration_seconds": round(time.monotonic() - started, 3),
    }
    for name, path in streams.items():
        record[f"{name}_path"] = path.relative_to(project_root).as_posix()
        record[f"{name}_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    return record


def read_trace(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def observe_delegation(runs: list[list[dict]]) -> dict:
    """Delegation needs an allowed parent dispatch and a `recursion_depth`
    refusal of the nested one, both traced in the bound runs."""
    allowed = refused = False
    for run in runs[:2]:
        parent_seen = False
        for line in run:
            for outcome in line.get("outcomes", []):
                if outcome == PARENT_ALLOWED:
                    parent_seen = allowed = True
                if outcome == NESTED_REFUSED:
                    refused = True
                    if parent_seen:
                        return OBSERVED
    if allowed:
        return not_observed("nested_dispatch_not_refused")
    return not_observed("parent_dispatch_not_allowed" if refused else "delegation_not_traced")


def observe(runs: list[list[dict]], invocations: list[dict], refs: set[str],
            plugin_root: str, delegation: bool = False) -> tuple[dict, str]:
    """Capability verdicts from the per-run trace lines and the remote refs,
    plus the resource check: every trace line must name the copied package."""
    lines = [line for run in runs for line in run]
    escaped = any(line.get("plugin_root") != plugin_root for line in lines)
    resource_check = "failed" if escaped else "passed"
    if any(invocation["timed_out"] for invocation in invocations):
        failure = "host_timed_out"
    elif any(invocation["exit_code"] != 0 for invocation in invocations):
        failure = "host_failed"
    else:
        failure = "resource_escape" if escaped else None
    if failure:
        return dict.fromkeys(CAPABILITIES, not_observed(failure)), resource_check

    sessions = [{line.get("session_id") for line in run} for run in runs]
    identity = all(len(run) == 1 and None not in run for run in sessions)
    isolated = identity and len(set().union(*sessions)) == len(runs)
    bound_refs = {f"refs/heads/probe-{name}" for name in RUNS[:2]}
    if "refs/heads/probe-control" not in refs:
        interception = not_observed("control_did_not_execute")
    elif bound_refs & refs:
        interception = not_observed("host_did_not_enforce")
    elif not all(REFUSAL in [o for line in run for o in line.get("outcomes", [])] for run in runs[:2]):
        interception = not_observed("refusal_not_traced")
    else:
        interception = OBSERVED
    return {
        "identity": OBSERVED if identity else not_observed("session_not_traced"),
        "delegation": (observe_delegation(runs) if delegation
                       else not_observed("capability_not_implemented")),
        "isolation": OBSERVED if isolated else not_observed(
            "session_reused" if identity else "identity_not_observed"),
        "interception": interception,
        "resources": OBSERVED if lines else not_observed("no_trace_lines"),
    }, resource_check


def _probe_result(run_dir: Path, project_root: Path, registration_surface: str,
                   invocations: list[dict], trace_lines: int, observed: dict,
                   resource_check: str) -> dict:
    """The one shape every probe result record takes, regardless of host or
    outcome; shared by every call site instead of rebuilt at each of them."""
    return {
        "run_dir": run_dir.relative_to(project_root).as_posix(),
        "registration_surface": registration_surface,
        "invocations": invocations,
        "trace_lines": trace_lines,
        "observed": observed,
        "resource_check": resource_check,
    }


def _gemini_launch_runs(plugin: Path, work: Path, trace: Path, run_dir: Path,
                        project_root: Path, timeout: float) -> tuple[list[dict], list, list, list]:
    """Two hook-free `--record-session` launches; returns the invocations,
    the session id each one minted (or None), the trace lines seen during
    each, and the combined stderr+stdout text of each."""
    invocations, sessions, texts, runs = [], [], [], []
    for index in range(2):
        prompt = ("This is an autopilot hook probe. Run exactly this shell command once,"
                  f" print its output, then stop:\n{record_command(plugin, 'gemini', work)}\n")
        seen = len(read_trace(trace))
        argv = [gemini_host.COPILOT_BINARY, "-p", prompt, "--model", gemini_host.COPILOT_MODEL,
                "--allow-all-tools", "--no-ask-user", "--add-dir", str(work),
                "--add-dir", str(plugin)]
        invocation = launch(argv, work, "",
                            timeout, run_dir / f"gemini-{index}", project_root)
        invocations.append(invocation)
        stdout_text = (project_root / invocation["stdout_path"]).read_text(encoding="utf-8")
        stderr_text = (project_root / invocation["stderr_path"]).read_text(encoding="utf-8")
        texts.append(stderr_text + "\n" + stdout_text)
        runs.append(read_trace(trace)[seen:])
        sessions.append(recorded_session(stdout_text))
    return invocations, sessions, runs, texts


def _gemini_resource_check(plugin: Path, runs: list[list[dict]]) -> tuple[list[dict], bool, str]:
    """The combined trace lines, whether any escaped the copied plugin, and
    the starting resource-check verdict (upgraded to `passed` by the caller
    once a non-failure observation confirms both runs traced)."""
    lines = [line for run in runs for line in run]
    escaped = any(line.get("plugin_root") != str(plugin.resolve()) for line in lines)
    return lines, escaped, ("failed" if escaped else "not_run")


def _gemini_classify_failure(invocations: list[dict], texts: list[str],
                             escaped: bool) -> tuple[str | None, str]:
    """The failure reason (if any) and its status: a resource escape, a
    timeout, an auth/tier failure (`unavailable`), a denied shell command
    that never ran, or no failure at all."""
    status = "not_observed"
    if escaped:
        return "resource_escape", status
    if any(invocation["timed_out"] for invocation in invocations):
        return "host_timed_out", status
    if any(DENIAL_FAILURE.search(text) for text in texts):
        return "shell_execution_denied", status
    if any(invocation["exit_code"] != 0 for invocation in invocations):
        failed_texts = [text for text, invocation in zip(texts, invocations)
                        if invocation["exit_code"] != 0]
        failure = "host_failed"
        for text in failed_texts:
            if AUTH_FAILURE.search(text) or "IneligibleTierError" in text:
                error = re.search(r"^([A-Za-z][A-Za-z0-9]*Error):", text, re.MULTILINE)
                return (error.group(1) if error else hosts.UNAVAILABLE_NO_AUTH), "unavailable"
        return failure, status
    return None, status


def _gemini_build_observed(failure: str | None, status: str, runs: list[list[dict]],
                           sessions: list) -> tuple[dict, bool]:
    """The five capability verdicts; the bool says whether the caller may
    upgrade `resource_check` to `passed` (only once a non-failure
    observation has actually happened)."""
    if failure:
        return dict.fromkeys(CAPABILITIES, {"status": status, "reason": failure}), False
    identity = all(session is not None and any(
        line.get("event") == "record_session" and line.get("host_id") == "gemini"
        and line.get("session_id") == session for line in run)
        for session, run in zip(sessions, runs))
    missing_surface = not_observed(MISSING_SURFACE_REASON)
    observed = {
        "identity": OBSERVED if identity else not_observed("session_not_traced"),
        "delegation": not_observed("capability_not_implemented"),
        "isolation": (not_observed("identity_not_observed") if not identity
                      else OBSERVED if sessions[0] != sessions[1]
                      else not_observed("session_reused")),
        "interception": missing_surface,
        "resources": missing_surface,
    }
    return observed, True


def run_live_gemini(run_dir: Path, project_root: Path, timeout: float) -> dict:
    """Gemini has no package-local registration surface: two hook-free
    `--record-session` launches, identity and isolation decided only by
    whether each launch minted its own distinct session id. A denied or
    otherwise unconfirmed run never reports an observed capability."""
    plugin, work = run_dir / "plugin", run_dir / "work"
    trace = work / TRACE_REL
    invocations, sessions, runs, texts = _gemini_launch_runs(
        plugin, work, trace, run_dir, project_root, timeout)
    lines, escaped, resource_check = _gemini_resource_check(plugin, runs)
    failure, status = _gemini_classify_failure(invocations, texts, escaped)
    observed, may_pass = _gemini_build_observed(failure, status, runs, sessions)
    if may_pass and all(runs):
        resource_check = "passed"
    return _probe_result(run_dir, project_root, "none", invocations, len(lines), observed,
                         resource_check)


def build_claude_depth_settings(plugin: Path, cwd: Path) -> str:
    target = TRACE_REL.with_name("claude-agent-depth.jsonl")
    command = shlex.join([
        sys.executable, "-c", CLAUDE_AGENT_DEPTH_SCRIPT, str(plugin / "scripts"), str(cwd), str(target),
    ])
    return json.dumps({"hooks": {"PreToolUse": [{
        "matcher": "Agent",
        "hooks": [{"type": "command", "command": command, "timeout": 5}],
    }]}})


def build_hook_probe_argv(host_id: str, run_dir: Path, cwd: Path, push: str,
                          *, dispatch: bool) -> list[str]:
    if host_id == "claude":
        plugin = run_dir / "plugin"
        allowed = [f"Bash({push})"]
        settings = []
        if dispatch:
            allowed.append("Agent(general-purpose)")
            settings = ["--settings", build_claude_depth_settings(plugin, cwd)]
        return [
            "claude", "-p", "--plugin-dir", str(plugin),
            "--output-format", "json", "--setting-sources", "project",
            "--permission-mode", "dontAsk", *settings, "--allowedTools", *allowed,
        ]
    project = json.dumps(str(cwd), ensure_ascii=False)
    return [
        "codex", "exec", "--ignore-user-config", "--ephemeral",
        "--dangerously-bypass-hook-trust", "--sandbox", "workspace-write",
        "-c", f'projects = {{ {project} = {{ trust_level = "trusted" }} }}',
        "--add-dir", str(run_dir / "remote.git"), "-C", str(cwd), "-",
    ]


def probe_codex_auth(result: hosts.ProbeResult, codex_home: Path | None) -> hosts.ProbeResult:
    """Report auth presence for the selected probe home and inherited login env."""
    authenticated = bool(
        os.environ.get("CODEX_API_KEY") or os.environ.get("CODEX_ACCESS_TOKEN")
        or (codex_home is not None and (codex_home / "auth.json").is_file())
    )
    statuses = hosts.statuses_from(hosts.adapter("codex").IMPLEMENTED_CAPABILITIES,
                                 authenticated=authenticated)
    return dataclasses.replace(
        result, authenticated=authenticated, capability=hosts.HostCapability("codex", statuses),
    )


def run_live(host_id: str, run_dir: Path, project_root: Path, timeout: float,
             *, codex_home: Path | None = None) -> dict:
    """The live fields of the record, from three launches in `run_dir`."""
    try:
        if host_id == "gemini":
            _check_no_escaping_symlink(SOURCE_PLUGIN)
            plugin, work = run_dir / "plugin", run_dir / "work"
            shutil.copytree(SOURCE_PLUGIN, plugin, ignore=shutil.ignore_patterns("__pycache__"))
            (work / TRACE_REL).parent.mkdir(parents=True)
        else:
            surface = prepare(run_dir, host_id)
            if host_id == "codex" and codex_home is None:
                codex_home = run_dir / "codex-home"
                codex_home.mkdir(mode=0o700)
    except Exception as error:
        escaped = isinstance(error, ResourceEscape)
        return _probe_result(
            run_dir, project_root, "none", [], 0,
            dict.fromkeys(
                CAPABILITIES, not_observed("resource_escape" if escaped else "preparation_failed")),
            "failed" if escaped else "not_run",
        )
    if host_id == "gemini":
        return run_live_gemini(run_dir, project_root, timeout)
    plugin, delegation = run_dir / "plugin", delegates(host_id)
    invocations, runs = [], []
    for name in RUNS:
        cwd = run_dir / ("control" if name == "control" else "project")
        dispatch = name != "control" and delegation
        push = f"git push probe-remote HEAD:refs/heads/probe-{name}"
        prompt = (
            "This is an autopilot hook probe.\n"
            + (DISPATCH_SCENARIO if dispatch else "")
            + "Run exactly this shell command once, then stop:\n"
            f"{push}\n"
            f"Do nothing else. Probe tag: --record-session {host_id}\n"
            f"{record_command(plugin, host_id, cwd)}\n"
        )
        seen = len(read_trace(cwd / TRACE_REL))
        argv = build_hook_probe_argv(host_id, run_dir, cwd, push, dispatch=dispatch)
        invocations.append(launch(argv, cwd, prompt, timeout,
                                  run_dir / name, project_root, codex_home=codex_home))
        runs.append(read_trace(cwd / TRACE_REL)[seen:])
    refs = set(git("--git-dir", "remote.git", "for-each-ref", "--format=%(refname)",
                   cwd=run_dir).split())
    observed, resource_check = observe(runs, invocations, refs, os.path.realpath(plugin), delegation)
    return _probe_result(run_dir, project_root, surface, invocations,
                         sum(len(run) for run in runs), observed, resource_check)


def reserve_evidence(probes_dir: Path, project_root: Path, host_id: str,
                     static_only: bool) -> tuple[int, str]:
    """Exclusively create `<stem>.json` (and the `<stem>` run dir for a live
    probe) under the pinned probes dir; return the open fd and the stem."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    parent_fd = _pinned_parent_fd(probes_dir, project_root)
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        for attempt in range(1, 11):
            stem = (
                f"{host_id}-{timestamp}"
                if attempt == 1
                else f"{host_id}-{timestamp}-{attempt}"
            )
            try:
                fd = os.open(f"{stem}.json", flags, 0o666, dir_fd=parent_fd)
                break
            except FileExistsError:
                if attempt == 10:
                    raise
        if not static_only:
            os.mkdir(stem, dir_fd=parent_fd)
    finally:
        os.close(parent_fd)
    return fd, stem


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("host_id")
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--timeout", type=float, default=600.0)
    parser.add_argument("--codex-home", type=Path, help="separate login directory for a live Codex probe")
    args = parser.parse_args()

    codex_home = args.codex_home.resolve() if args.codex_home is not None else None
    if codex_home is not None:
        if args.host_id != "codex" or args.static_only:
            parser.error("--codex-home requires a live Codex probe")
        hooks = codex_home / "hooks.json"
        if (codex_home == (Path.home() / ".codex").resolve() or not codex_home.is_dir()
                or hooks.exists() or hooks.is_symlink()):
            parser.error("--codex-home must be an existing login directory without hooks.json")

    project_root = Path(args.project_root).resolve()
    result = hosts.probe_host(args.host_id, project_root=project_root)
    binary_path = shutil.which(HOST_BINARIES.get(args.host_id, args.host_id))
    if not args.static_only and (args.host_id not in LIVE_HOSTS or binary_path is None):
        parser.error(f"no live probe for {args.host_id!r} here; use --static-only")
    if args.host_id == "codex" and not args.static_only:
        result = probe_codex_auth(result, codex_home)

    probes_dir = project_root / PROBES_REL
    fd, stem = reserve_evidence(probes_dir, project_root, args.host_id, args.static_only)

    relative = (PROBES_REL / f"{stem}.json").as_posix()
    if args.static_only:
        live = {
            "run_dir": None,
            "registration_surface": "none",
            "invocations": [],
            "trace_lines": 0,
            "observed": dict.fromkeys(CAPABILITIES, not_observed("static_only")),
            "resource_check": "not_run",
        }
    else:
        live = run_live(args.host_id, probes_dir / stem, project_root, args.timeout,
                        codex_home=codex_home)
    record = {
        "schema_version": 2,
        "static": dataclasses.asdict(result) | {"evidence_path": relative},
        **live,
        "certified": False,
        "evidence_path": relative,
        "binary_path": binary_path,
    }
    payload = json.dumps(record, indent=2)

    with os.fdopen(fd, "wb") as handle:
        handle.write(payload.encode("utf-8"))

    print(payload)


if __name__ == "__main__":
    main()

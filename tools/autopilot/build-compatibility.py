#!/usr/bin/env python3
"""Generates per-host compatibility bundles from contracts/hosts.json
(schema_version 2) and each adapter's own declared-and-implemented
capability set, gated through hosts.adapter() so an unknown host_id raises
before any module is imported.

Writes plugins/autopilot/compatibility/<host_id>.json for every host
declared in the contract, and plugins/autopilot/compatibility/<host_id>/hooks.json
for every host whose contract declaration carries a non-null registration.
The tool never probes a live host, so the bundles are identical on every
machine. A declared capability set that does not equal the adapter's own
IMPLEMENTED_CAPABILITIES aborts the build with a non-zero exit and leaves
no file behind.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import secrets
import sys
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parent.parent.parent / "plugins" / "autopilot" / "scripts"),
)

hosts = importlib.import_module("hosts")
guards = importlib.import_module("guards")

ALL_DUTIES = tuple(duty.value for duty in guards.GuardDuty)
_HOOK_COMMAND = 'python3 "{root}/scripts/autopilot.py" --hook {host_id} --event {event}'


def _implemented(host_id: str) -> frozenset[str]:
    """The adapter's own IMPLEMENTED_CAPABILITIES - a code fact, read without
    probing, so the generated bundle cannot depend on this machine. Resolved
    through hosts.adapter() so an unknown host_id raises before any import."""
    return hosts.adapter(host_id).IMPLEMENTED_CAPABILITIES


def _synthetic_payload(event: str, matcher: str | None) -> dict:
    """A deterministic payload shaped to trip exactly the duty calls a real
    hook of this event/matcher would make, so duty coverage is a code fact
    derived from translate_hook, never a hand-copied table."""
    payload: dict = {"cwd": "/tmp", "session_id": "s-1"}
    if event not in ("PreToolUse", "PostToolUse"):
        return payload
    tool_name = matcher.split("|")[0] if matcher else None
    payload["tool_name"] = tool_name
    if tool_name == "Bash":
        payload["tool_input"] = {"command": "git push origin main"}
    elif tool_name == "apply_patch":
        payload["tool_input"] = {"patch": "*** Add File: a.txt\n+x\n"}
    elif tool_name == "Skill":
        payload["tool_input"] = {"skill": "autopilot:work"}
    elif tool_name == "Agent":
        payload["tool_input"] = {"prompt": "dispatch autopilot:work"}
    else:
        payload["tool_input"] = {"file_path": "/tmp/a.txt"}
    return payload


def _covered_duties(host_id: str) -> set[str]:
    """The duty names some registration of `host_id` maps to, discovered by
    feeding each of its HOOK_REGISTRATIONS a synthetic payload through its
    own translate_hook - never a hardcoded per-host table."""
    module = hosts.adapter(host_id)
    registrations = getattr(module, "HOOK_REGISTRATIONS", ())
    found: set[str] = set()
    for registration in registrations:
        payload = _synthetic_payload(registration.event, registration.matcher)
        for duty_call in module.translate_hook(registration.event, payload):
            found.add(duty_call.duty.value)
    return found


def _duty_coverage(host_id: str, declaration: dict) -> dict[str, str]:
    registration = declaration.get("registration")
    if registration is None:
        reason = declaration.get("blockers", {}).get("interception")
        return {duty: f"blocked:{reason}" for duty in ALL_DUTIES}
    found = _covered_duties(host_id)
    return {duty: ("intercepted" if duty in found else "not_applicable_on_host") for duty in ALL_DUTIES}


def _validate(host_id: str, declaration: dict) -> str | None:
    """The first violation of the §3 invariants for `host_id`, or None."""
    declared = set(declaration["capabilities"])
    implemented = _implemented(host_id)
    overclaimed = sorted(declared - implemented)
    if overclaimed:
        return f"host {host_id!r}: declared capability {overclaimed[0]!r} is unimplemented"
    underclaimed = sorted(implemented - declared)
    if underclaimed:
        return f"host {host_id!r}: implemented capability {underclaimed[0]!r} is undeclared"
    module = hosts.adapter(host_id)
    if declaration.get("session_env_var") != module.SESSION_ENV_VAR:
        return f"host {host_id!r}: session_env_var does not match the adapter's SESSION_ENV_VAR"
    has_registration = declaration.get("registration") is not None
    if has_registration != ("interception" in declared):
        return f"host {host_id!r}: registration must be non-null iff interception is declared"
    for capability, reason in declaration.get("blockers", {}).items():
        if capability in declared:
            continue
        if not reason:
            return f"host {host_id!r}: blocker for {capability!r} has no reason"
    return None


def _bundle(host_id: str, declaration: dict) -> dict:
    declared = sorted(declaration["capabilities"])
    return {
        "schema_version": 2,
        "host_id": host_id,
        "capabilities": declared,
        "probe_kind": "static",
        "certified": False,
        "registration": declaration.get("registration"),
        "duty_coverage": _duty_coverage(host_id, declaration),
        "blockers": declaration.get("blockers", {}),
    }


def _hooks_asset(host_id: str, declaration: dict) -> dict | None:
    registration = declaration.get("registration")
    if registration is None:
        return None
    module = hosts.adapter(host_id)
    events: dict[str, list[dict]] = {}
    for reg in module.HOOK_REGISTRATIONS:
        entry: dict = {}
        if reg.matcher is not None:
            entry["matcher"] = reg.matcher
        entry["hooks"] = [
            {
                "type": "command",
                "command": _HOOK_COMMAND.format(
                    root=module.PLUGIN_ROOT_EXPR, host_id=host_id, event=reg.event
                ),
                "timeout": reg.timeout,
            }
        ]
        events.setdefault(reg.event, []).append(entry)
    return {"hooks": events}


def _require_contained(path: Path, plugin_root: Path) -> Path:
    """`path` resolved and proven to be `plugin_root` or one of its
    descendants. Mirrors the containment check in
    plugins/autopilot/scripts/guards.py's _store_path_verdict. Raises
    ValueError rather than letting a write/unlink escape the plugin root."""
    resolved = path.resolve()
    resolved_root = plugin_root.resolve()
    if resolved != resolved_root and not resolved.is_relative_to(resolved_root):
        raise ValueError(f"path {path} escapes the plugin root {plugin_root}")
    return resolved


def _validate_all_contained(paths: list[Path], plugin_root: Path) -> None:
    """Every path a build would unlink or write, checked up front - so a
    later rejection can never leave an earlier write or unlink from the same
    build already on disk."""
    for path in paths:
        _require_contained(path, plugin_root)


def _check(planned: dict[Path, dict], existing: set[Path]) -> None:
    """The `--check` branch of main(): exit 1 on the first mismatch between
    `planned` and what is already on disk; exit 0 (return) otherwise."""
    for path in sorted(planned):
        expected = json.dumps(planned[path], indent=2) + "\n"
        if not path.is_file():
            print(f"missing: {path}", file=sys.stderr)
            sys.exit(1)
        if path.read_text(encoding="utf-8") != expected:
            print(f"differs: {path}", file=sys.stderr)
            sys.exit(1)
    for path in sorted(existing - set(planned)):
        print(f"extra: {path}", file=sys.stderr)
        sys.exit(1)


def _planned_files(contract: dict, compatibility_dir: Path) -> dict[Path, dict]:
    plugin_root = compatibility_dir.parent
    planned: dict[Path, dict] = {}
    for host_id, declaration in contract["hosts"].items():
        planned[compatibility_dir / f"{host_id}.json"] = _bundle(host_id, declaration)
        hooks = _hooks_asset(host_id, declaration)
        if hooks is not None:
            asset = declaration["registration"]["asset"]
            if asset != f"compatibility/{host_id}/hooks.json":
                raise ValueError(f"host {host_id!r}: registration asset must be "
                                 f"compatibility/{host_id}/hooks.json, not {asset!r}")
            asset_path = plugin_root / asset
            _require_contained(asset_path, plugin_root)
            planned[asset_path] = hooks
    return planned


def _existing_files(compatibility_dir: Path) -> set[Path]:
    if not compatibility_dir.is_dir() or compatibility_dir.is_symlink():
        return set()
    found = {p for p in compatibility_dir.glob("*.json") if p.is_file()}
    for host_dir in compatibility_dir.iterdir():
        if host_dir.is_dir() and not host_dir.is_symlink():
            hooks_path = host_dir / "hooks.json"
            if hooks_path.is_file():
                found.add(hooks_path)
    return found


_DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW


def _pinned_dir(plugin_root: Path, directory: Path, *, create: bool) -> int:
    """A descriptor for `directory`, opened one component at a time from
    `plugin_root` with O_NOFOLLOW, so a component replaced by a symlink
    after validation raises instead of redirecting the operation."""
    fd = os.open(plugin_root, os.O_RDONLY | os.O_DIRECTORY)
    for part in directory.relative_to(plugin_root).parts:
        try:
            if create:
                try:
                    os.mkdir(part, 0o755, dir_fd=fd)
                except FileExistsError:
                    pass
            child = os.open(part, _DIR_FLAGS, dir_fd=fd)
        finally:
            os.close(fd)
        fd = child
    return fd


def _unlink_pinned(plugin_root: Path, path: Path) -> None:
    fd = _pinned_dir(plugin_root, path.parent, create=False)
    try:
        os.unlink(path.name, dir_fd=fd)
    finally:
        os.close(fd)


def _write_pinned(plugin_root: Path, path: Path, text: str) -> None:
    """Write `text` to a fresh exclusive temp file in the pinned parent,
    then replace `path` relative to the same descriptor; a failed write
    removes the temp file."""
    fd = _pinned_dir(plugin_root, path.parent, create=True)
    tmp_name: str | None = None
    try:
        tmp_name = f".{path.name}.{secrets.token_hex(8)}"
        out = os.open(tmp_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644,
                      dir_fd=fd)
        os.fchmod(out, 0o644)  # independent of the caller's umask
        with os.fdopen(out, "w", encoding="utf-8") as stream:
            stream.write(text)
        os.replace(tmp_name, path.name, src_dir_fd=fd, dst_dir_fd=fd)
        tmp_name = None
    finally:
        if tmp_name is not None:
            try:
                os.unlink(tmp_name, dir_fd=fd)
            except FileNotFoundError:
                pass
        os.close(fd)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", default=".")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    contract_path = project_root / "plugins" / "autopilot" / "contracts" / "hosts.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))

    for host_id, declaration in contract["hosts"].items():
        violation = _validate(host_id, declaration)
        if violation is not None:
            print(violation, file=sys.stderr)
            sys.exit(1)

    plugin_root = project_root / "plugins" / "autopilot"
    compatibility_dir = plugin_root / "compatibility"
    try:
        planned = _planned_files(contract, compatibility_dir)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    existing = _existing_files(compatibility_dir)

    try:
        _validate_all_contained(sorted(existing - set(planned)) + sorted(planned), plugin_root)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)

    if args.check:
        _check(planned, existing)
        return

    try:
        for path in existing - set(planned):
            _unlink_pinned(plugin_root, path)
        for path, obj in planned.items():
            _write_pinned(plugin_root, path, json.dumps(obj, indent=2) + "\n")
    except OSError as exc:
        print(f"refusing to write outside the validated tree: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

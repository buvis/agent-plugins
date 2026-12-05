"""probe_host dispatches by host_id through adapter() and passes adapter results through unchanged."""

from __future__ import annotations

import dataclasses
import hashlib
import importlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import types
import unittest
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

import tomllib
from probe_host_support import (
    FAKE_STDOUT_MARK,
    install_fake_hosts,
    pre_tool_use_commands,
)

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "plugins" / "autopilot" / "scripts"
PROBE_HOST = ROOT / "tools" / "autopilot" / "probe-host.py"
_AUTH_VARS = (
    "CODEX_API_KEY", "GH_TOKEN", "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN",
)
_SENTINEL = "ap00014-secret-sentinel-4f1c8e"
_DECOY_VARS = ("AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN", "OPENAI_API_KEY", "NPM_TOKEN")
_DECOY_SENTINEL = "ap00014-decoy-sentinel-9b3d7a"
PROBES_REL = Path("docs") / "dev" / "tmp" / "autopilot" / "probes"
RECORD_KEYS = frozenset(
    {
        "schema_version",
        "static",
        "run_dir",
        "registration_surface",
        "invocations",
        "trace_lines",
        "observed",
        "resource_check",
        "certified",
        "evidence_path",
        "binary_path",
    }
)
STATIC_KEYS = frozenset(
    {
        "host_id",
        "available",
        "capability",
        "probed_at",
        "evidence_path",
        "probe_kind",
        "unavailable_reason",
        "authenticated",
        "certified",
    }
)
TRACE_REL = Path("docs") / "dev" / "tmp" / "autopilot" / "hook-trace.jsonl"
SOURCE_PLUGIN = (ROOT / "plugins" / "autopilot").resolve()
RUNS = ("bound-1", "bound-2", "control")
PROBE_REFS = frozenset(f"refs/heads/probe-{run}" for run in RUNS)
OBSERVED = {"status": "observed", "reason": None}
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

hosts = importlib.import_module("hosts")
jobs = importlib.import_module("jobs")
fakes = importlib.import_module("host_fakes")

HOST_IDS = ("claude", "codex", "gemini")
NEAR_MISSES = ("claudex", "Claude", "", "codex ", "gemini2", "laude", "CODEX")
PROJECT_ROOTS = {
    "claude": Path("/tmp/project-alpha"),
    "codex": Path("/tmp/project-beta"),
    "gemini": Path("/tmp/project-gamma"),
}
PROBED_AT = {
    "claude": "2026-11-08T10:00:00+00:00",
    "codex": "2026-11-08T11:30:00+00:00",
    "gemini": "2026-11-07T23:59:59+00:00",
}
EVIDENCE_PATHS = {
    "claude": "docs/dev/tmp/evidence/claude.json",
    "codex": "docs/dev/tmp/evidence/codex.json",
    "gemini": None,
}


def _status(name: str, status: str, reason: str | None) -> object:
    return hosts.CapabilityStatus(name=name, status=status, reason=reason)


def _statuses_for(host_id: str) -> dict:
    """Two distinct per-host capability maps so a hardcoded map cannot pass."""
    if host_id == "claude":
        rows = {
            "identity": ("supported", None),
            "delegation": ("supported", None),
            "isolation": ("unavailable", hosts.UNAVAILABLE_NO_AUTH),
            "interception": ("unimplemented", None),
        }
    else:
        rows = {
            "identity": ("unavailable", hosts.UNAVAILABLE_NO_BINARY),
            "delegation": ("unimplemented", None),
            "isolation": ("supported", None),
            "interception": ("supported", None),
        }
    return {name: _status(name, *rows[name]) for name in hosts.CAPABILITY_NAMES}


def _available_kwargs(host_id: str, probed_at: str, evidence_path: str | None) -> dict:
    return {
        "host_id": host_id,
        "available": True,
        "capability": hosts.HostCapability(host_id=host_id, statuses=_statuses_for(host_id)),
        "probed_at": probed_at,
        "evidence_path": evidence_path,
        "authenticated": True,
    }


def _unavailable_kwargs(host_id: str, probed_at: str, evidence_path: str | None) -> dict:
    return {
        "host_id": host_id,
        "available": False,
        "capability": None,
        "probed_at": probed_at,
        "evidence_path": evidence_path,
        "unavailable_reason": hosts.UNAVAILABLE_NO_BINARY,
    }


_Builder = Callable[[str, str, "str | None"], dict]


def _baseline_variants(builder: _Builder) -> list[tuple[str, dict]]:
    """Every host_id, a fixture timestamp and a freshly minted one, a fixture
    evidence path and a novel one: an invariant gated on any of those values
    still has to run here."""
    variants = []
    for host_id in HOST_IDS:
        for probed_at in (PROBED_AT[host_id], datetime.now(timezone.utc).isoformat()):
            for evidence_path in (
                EVIDENCE_PATHS[host_id],
                f"docs/dev/tmp/evidence/{uuid.uuid4().hex}.json",
            ):
                variants.append((host_id, builder(host_id, probed_at, evidence_path)))
    return variants


def _available_result(host_id: str) -> object:
    return hosts.ProbeResult(
        **_available_kwargs(host_id, PROBED_AT[host_id], EVIDENCE_PATHS[host_id])
    )


def _unavailable_result(host_id: str) -> object:
    return hosts.ProbeResult(
        **_unavailable_kwargs(host_id, PROBED_AT[host_id], EVIDENCE_PATHS[host_id])
    )


class FakeAdapters:
    """Keyword-only fake probe functions that record every call and return a prebuilt ProbeResult.

    Installed as fake sibling modules under a unique name per host_id, so
    `hosts.adapter()` (which imports `hosts.ADAPTERS[host_id]`) resolves to them."""

    def __init__(self, results: dict) -> None:
        self.results = results
        self.calls: list[tuple[str, dict]] = []
        self.module_names = {host_id: f"_fake_adapter_{host_id}_{uuid.uuid4().hex}" for host_id in results}

    def table(self) -> dict:
        return dict(self.module_names)

    def install_modules(self) -> None:
        for host_id, module_name in self.module_names.items():
            module = types.ModuleType(module_name)
            module.probe = self._make(host_id)
            sys.modules[module_name] = module

    def _make(self, host_id: str):
        def fake_probe(*, project_root):
            self.calls.append((host_id, {"project_root": project_root}))
            outcome = self.results[host_id]
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

        return fake_probe


class ProbeHostDispatchTest(unittest.TestCase):
    def install(self, results: dict) -> FakeAdapters:
        fakes = FakeAdapters(results)
        fakes.install_modules()
        for module_name in fakes.module_names.values():
            self.addCleanup(sys.modules.pop, module_name, None)
        patcher = mock.patch.object(hosts, "ADAPTERS", fakes.table())
        patcher.start()
        self.addCleanup(patcher.stop)
        return fakes

    def install_all_available(self) -> FakeAdapters:
        return self.install({host_id: _available_result(host_id) for host_id in HOST_IDS})

    def test_probe_host_calls_only_the_adapter_matching_host_id(self) -> None:
        for host_id in HOST_IDS:
            with self.subTest(host_id=host_id):
                fakes = self.install_all_available()
                hosts.probe_host(host_id, project_root=PROJECT_ROOTS[host_id])
                self.assertEqual([call[0] for call in fakes.calls], [host_id])

    def test_probe_host_forwards_project_root_as_keyword_unchanged(self) -> None:
        for host_id in HOST_IDS:
            with self.subTest(host_id=host_id):
                fakes = self.install_all_available()
                root = PROJECT_ROOTS[host_id]
                hosts.probe_host(host_id, project_root=root)
                self.assertEqual(len(fakes.calls), 1)
                received = fakes.calls[0][1]["project_root"]
                self.assertIs(received, root)
                self.assertEqual(received, root)

    def test_probe_host_forwards_distinct_roots_on_successive_calls(self) -> None:
        fakes = self.install_all_available()
        first = Path("/srv/one")
        second = Path("/srv/two")
        hosts.probe_host("codex", project_root=first)
        hosts.probe_host("codex", project_root=second)
        self.assertEqual([call[1]["project_root"] for call in fakes.calls], [first, second])

    def test_probe_host_returns_the_adapter_result_object_unmodified(self) -> None:
        for host_id in HOST_IDS:
            with self.subTest(host_id=host_id):
                expected = _available_result(host_id)
                self.install({h: (expected if h == host_id else _available_result(h)) for h in HOST_IDS})
                result = hosts.probe_host(host_id, project_root=PROJECT_ROOTS[host_id])
                self.assertIs(result, expected)
                self.assertEqual(result.host_id, host_id)
                self.assertEqual(result.probed_at, PROBED_AT[host_id])
                self.assertEqual(result.evidence_path, EVIDENCE_PATHS[host_id])

    def test_available_result_preserves_each_capability_status(self) -> None:
        self.assertEqual(hosts.CAPABILITY_NAMES, ("identity", "delegation", "isolation", "interception"))
        for host_id in HOST_IDS:
            with self.subTest(host_id=host_id):
                self.install_all_available()
                result = hosts.probe_host(host_id, project_root=PROJECT_ROOTS[host_id])
                self.assertTrue(result.available)
                self.assertEqual(result.capability.host_id, host_id)
                self.assertEqual(result.capability.statuses, _statuses_for(host_id))
                self.assertEqual(tuple(result.capability.statuses), hosts.CAPABILITY_NAMES)

    def test_available_statuses_differ_between_hosts_as_reported(self) -> None:
        self.assertEqual(hosts.UNAVAILABLE_NO_BINARY, "no_binary")
        self.assertEqual(hosts.UNAVAILABLE_NO_AUTH, "no_auth")
        self.assertNotEqual(hosts.UNAVAILABLE_NO_BINARY, hosts.UNAVAILABLE_NO_AUTH)
        self.install_all_available()
        claude = hosts.probe_host("claude", project_root=PROJECT_ROOTS["claude"])
        codex = hosts.probe_host("codex", project_root=PROJECT_ROOTS["codex"])
        self.assertEqual(claude.capability.statuses["isolation"].status, "unavailable")
        self.assertEqual(claude.capability.statuses["isolation"].reason, "no_auth")
        self.assertEqual(codex.capability.statuses["isolation"].status, "supported")
        self.assertIsNone(codex.capability.statuses["isolation"].reason)
        self.assertEqual(codex.capability.statuses["identity"].reason, "no_binary")
        self.assertEqual(codex.capability.statuses["delegation"].status, "unimplemented")
        self.assertIsNone(codex.capability.statuses["delegation"].reason)

    def test_unavailable_result_has_no_capability(self) -> None:
        for host_id in HOST_IDS:
            with self.subTest(host_id=host_id):
                expected = _unavailable_result(host_id)
                self.install({h: (expected if h == host_id else _available_result(h)) for h in HOST_IDS})
                result = hosts.probe_host(host_id, project_root=PROJECT_ROOTS[host_id])
                self.assertIs(result, expected)
                self.assertFalse(result.available)
                self.assertIsNone(result.capability)
                self.assertEqual(result.probed_at, PROBED_AT[host_id])

    def test_unknown_host_id_raises_value_error_without_calling_any_adapter(self) -> None:
        for host_id in NEAR_MISSES:
            with self.subTest(host_id=host_id):
                fakes = self.install_all_available()
                with self.assertRaises(ValueError) as caught:
                    hosts.probe_host(host_id, project_root=PROJECT_ROOTS["claude"])
                self.assertIn("unknown host_id", str(caught.exception))
                self.assertEqual(fakes.calls, [])

    def test_unknown_host_id_message_names_the_full_rejected_id(self) -> None:
        self.install_all_available()
        for host_id in ("claude-code-preview", "", "codex "):
            with self.subTest(host_id=host_id):
                with self.assertRaises(ValueError) as caught:
                    hosts.probe_host(host_id, project_root=PROJECT_ROOTS["claude"])
                message = str(caught.exception)
                self.assertIn("unknown host_id", message)
                self.assertIn(repr(host_id), message)

    def test_dispatch_uses_the_adapter_table_not_a_fixed_host_list(self) -> None:
        fakes = self.install({"codex": _available_result("codex")})
        with self.assertRaises(ValueError) as caught:
            hosts.probe_host("claude", project_root=PROJECT_ROOTS["claude"])
        self.assertIn("unknown host_id", str(caught.exception))
        self.assertEqual(fakes.calls, [])
        result = hosts.probe_host("codex", project_root=PROJECT_ROOTS["codex"])
        self.assertEqual(result.host_id, "codex")
        self.assertEqual([call[0] for call in fakes.calls], ["codex"])

    def test_empty_adapter_table_rejects_every_host_id(self) -> None:
        self.install({})
        for host_id in (*HOST_IDS, "kiro", "copilot", uuid.uuid4().hex):
            with self.subTest(host_id=host_id):
                with self.assertRaises(ValueError) as caught:
                    hosts.probe_host(host_id, project_root=PROJECT_ROOTS["claude"])
                self.assertIn("unknown host_id", str(caught.exception))

    def test_adapter_exception_propagates_to_the_caller(self) -> None:
        failures = (
            RuntimeError("probe exploded"),
            OSError("binary unreadable"),
            ValueError("bad adapter output"),
            KeyboardInterrupt(),
        )
        for failure in failures:
            with self.subTest(failure=type(failure).__name__):
                fakes = self.install({"claude": _available_result("claude"), "gemini": failure})
                with self.assertRaises(type(failure)) as caught:
                    hosts.probe_host("gemini", project_root=PROJECT_ROOTS["gemini"])
                self.assertIs(caught.exception, failure)
                self.assertEqual([call[0] for call in fakes.calls], ["gemini"])

    def test_non_probe_result_adapter_return_is_passed_through_unreplaced(self) -> None:
        for outcome in (None, object()):
            with self.subTest(outcome=outcome):
                fakes = self.install({"codex": outcome, "claude": _available_result("claude")})
                result = hosts.probe_host("codex", project_root=PROJECT_ROOTS["codex"])
                self.assertIs(result, outcome)
                self.assertEqual([call[0] for call in fakes.calls], ["codex"])

    def test_project_root_is_required_and_keyword_only(self) -> None:
        fakes = self.install_all_available()
        with self.assertRaises(TypeError):
            hosts.probe_host("codex")
        with self.assertRaises(TypeError):
            hosts.probe_host("codex", Path("/x"))
        self.assertEqual(fakes.calls, [])


class ProbeResultImmutabilityTest(unittest.TestCase):
    def test_probe_result_capability_and_status_reject_field_assignment(self) -> None:
        result = _available_result("claude")
        capability = result.capability
        status = capability.statuses["isolation"]
        cases = (
            (result, "available", False),
            (capability, "host_id", "codex"),
            (status, "status", "available"),
        )
        for instance, field, value in cases:
            with self.subTest(type=type(instance).__name__):
                before = getattr(instance, field)
                with self.assertRaises(dataclasses.FrozenInstanceError):
                    setattr(instance, field, value)
                self.assertEqual(getattr(instance, field), before)


class CapabilityStatusValidationTest(unittest.TestCase):
    def test_capability_status_rejects_unknown_status(self) -> None:
        for status in hosts.CAPABILITY_STATUSES:
            reason = hosts.UNAVAILABLE_NO_AUTH if status == "unavailable" else None
            with self.subTest(status=status):
                self.assertEqual(_status("identity", status, reason).status, status)
        for status in ("available", "Supported", "", "unsupported"):
            with self.subTest(status=status):
                with self.assertRaises(ValueError) as caught:
                    _status("identity", status, None)
                message = str(caught.exception)
                self.assertIn("status", message)
                self.assertNotIn("name", message)
                self.assertNotIn("reason", message)


class ProbeResultInvariantTest(unittest.TestCase):
    """__post_init__ refuses every self-contradictory ProbeResult. A validator
    with no test for its own rejections is the next thing to rot."""

    def assert_rejects_one(self, baseline: dict, **override) -> None:
        # Control: the untouched baseline must construct, so a __post_init__
        # that raises unconditionally cannot pass these tests.
        self.assertIsInstance(hosts.ProbeResult(**baseline), hosts.ProbeResult)
        with self.assertRaises(ValueError):
            hosts.ProbeResult(**{**baseline, **override})

    def assert_rejects(self, builder: _Builder, **override) -> None:
        """Rejection holds for every host_id and every timestamp, so the
        invariant cannot be gated on a fixture value and skipped on a real
        probe."""
        for host_id, baseline in _baseline_variants(builder):
            with self.subTest(host_id=host_id, probed_at=baseline["probed_at"]):
                self.assert_rejects_one(baseline, **override)

    def test_rejects_an_available_result_with_no_capability(self) -> None:
        self.assert_rejects(_available_kwargs, capability=None)

    def test_rejects_an_available_result_that_also_carries_a_reason(self) -> None:
        self.assert_rejects(_available_kwargs, unavailable_reason=hosts.UNAVAILABLE_NO_AUTH)

    def test_rejects_an_available_result_that_never_recorded_auth(self) -> None:
        self.assert_rejects(_available_kwargs, authenticated=None)

    def test_rejects_an_unavailable_result_that_carries_a_capability(self) -> None:
        for host_id, baseline in _baseline_variants(_unavailable_kwargs):
            with self.subTest(host_id=host_id, probed_at=baseline["probed_at"]):
                self.assert_rejects_one(
                    baseline,
                    capability=hosts.HostCapability(
                        host_id=host_id, statuses=_statuses_for(host_id)
                    ),
                )

    def test_rejects_an_unavailable_result_with_no_reason(self) -> None:
        self.assert_rejects(_unavailable_kwargs, unavailable_reason=None)

    def test_rejects_an_unavailable_result_that_recorded_auth(self) -> None:
        for authenticated in (True, False):
            with self.subTest(authenticated=authenticated):
                self.assert_rejects(_unavailable_kwargs, authenticated=authenticated)

    def test_rejects_a_live_probe_kind(self) -> None:
        self.assert_rejects(_available_kwargs, probe_kind="live")

    def test_rejects_a_certified_result(self) -> None:
        self.assert_rejects(_available_kwargs, certified=True)


def _probe_env(**overrides: str) -> dict:
    """The real environment with every auth var, and four unrelated
    secret-shaped vars, replaced by a distinctive sentinel. PATH survives, so
    the interpreter still runs, and no assertion reads a real auth value."""
    seeded = dict.fromkeys(_AUTH_VARS, _SENTINEL) | dict.fromkeys(_DECOY_VARS, _DECOY_SENTINEL)
    env = {k: v for k, v in os.environ.items() if k not in seeded}
    return env | seeded | overrides


def _run_probe(host_id: str, project_root: Path, *extra: str, cwd: Path, env: dict):
    return subprocess.run(
        [sys.executable, str(PROBE_HOST), host_id, "--project-root", str(project_root), *extra],
        check=False,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def _parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class ProbeHostEvidenceRecordTest(unittest.TestCase):
    """The artifact probe-host.py writes must describe itself, say no host was
    invoked, and carry no auth value."""

    def sole_evidence(self, project_root: Path) -> Path:
        written = sorted((project_root / PROBES_REL).iterdir())
        self.assertEqual(len(written), 1, written)
        return written[0]

    def test_probe_host_evidence_names_its_own_path_and_binary(self) -> None:
        """The written record identifies its own artifact, labels the probe static,
        and carries no auth value."""
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw).resolve()
            project_root = root / "project"
            project_root.mkdir()
            cwd = root / "elsewhere"
            cwd.mkdir()
            before = datetime.now(timezone.utc).replace(microsecond=0)
            completed = _run_probe(
                "claude", project_root, "--static-only", cwd=cwd, env=_probe_env()
            )
            after = datetime.now(timezone.utc)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(sorted(cwd.iterdir()), [], "evidence landed beside cwd, not --project-root")
            evidence_file = self.sole_evidence(project_root)
            text = evidence_file.read_text(encoding="utf-8")
            record = json.loads(text)
            self.assertEqual(frozenset(record), RECORD_KEYS)
            self.assertEqual(record["schema_version"], 2)
            self.assertEqual(record["invocations"], [])
            static = record["static"]
            self.assertEqual(frozenset(static), STATIC_KEYS)
            self.assertEqual(static["host_id"], "claude")
            self.assertEqual(
                record["evidence_path"], evidence_file.relative_to(project_root).as_posix()
            )
            self.assertEqual(static["probe_kind"], "static")
            self.assertIs(record["certified"], False)
            self.assertIs(static["certified"], False)
            self.assertIsInstance(static["available"], bool)
            self.assertEqual(static["capability"] is None, not static["available"])
            probed_at = _parse_utc(static["probed_at"])
            self.assertEqual(probed_at.utcoffset(), timedelta(0))
            self.assertGreaterEqual(probed_at, before)
            self.assertLessEqual(probed_at, after)
            binary_path = record["binary_path"]
            if binary_path is not None:
                self.assertTrue(Path(binary_path).exists(), binary_path)
                self.assertEqual(Path(binary_path).name, "claude")
            self.assertEqual(json.loads(completed.stdout), record)
            self.assertNotIn(_SENTINEL, text)
            self.assertNotIn(_DECOY_SENTINEL, text)

    def test_probe_host_launches_no_host_process(self) -> None:
        """A `claude` on PATH that marks its own execution must stay unexecuted
        under --static-only: that mode observes PATH and auth presence only."""
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw).resolve()
            project_root = root / "project"
            project_root.mkdir()
            bin_dir = root / "bin"
            bin_dir.mkdir()
            marker = root / "host-was-launched"
            fake = bin_dir / "claude"
            fake.write_text(f'#!/bin/sh\n: > "{marker}"\n', encoding="utf-8")
            fake.chmod(0o755)
            completed = _run_probe(
                "claude", project_root, "--static-only", cwd=root,
                env=_probe_env(PATH=str(bin_dir)),
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertFalse(marker.exists(), "probe-host.py executed the host binary")
            record = json.loads(self.sole_evidence(project_root).read_text(encoding="utf-8"))
            self.assertEqual(record["static"]["probe_kind"], "static")
            self.assertIs(record["certified"], False)
            self.assertEqual(record["invocations"], [])
            self.assertEqual((record["static"]["available"], record["static"]["authenticated"]), (True, True))
            self.assertEqual(record["binary_path"], str(fake))

    def test_undispatchable_host_id_exits_nonzero_and_writes_no_evidence(self) -> None:
        """An unknown or traversal-shaped host_id fails loudly and leaves no
        file anywhere, inside the probes dir or outside it."""
        for host_id in ("kiro", "", "claude/../../../../tmp/pwned"):
            with self.subTest(host_id=host_id), tempfile.TemporaryDirectory() as raw:
                root = Path(raw).resolve()
                project_root = root / "project"
                project_root.mkdir()
                cwd = root / "elsewhere"
                cwd.mkdir()
                completed = _run_probe(host_id, project_root, cwd=cwd, env=_probe_env())
                self.assertNotEqual(completed.returncode, 0, completed.stdout)
                self.assertEqual(sorted(root.rglob("*.json")), [])
                self.assertEqual(sorted(cwd.iterdir()), [])

    def test_probe_host_refuses_a_symlinked_probes_dir(self) -> None:
        """A probes dir replaced by a symlink is refused, not followed, so no
        write escapes docs/dev/tmp/autopilot/probes/."""
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw).resolve()
            outside = root / "outside"
            outside.mkdir()
            link = root / "project" / PROBES_REL
            link.parent.mkdir(parents=True)
            link.symlink_to(outside, target_is_directory=True)
            completed = _run_probe(
                "claude", root / "project", "--static-only", cwd=root, env=_probe_env()
            )
            self.assertNotEqual(completed.returncode, 0, completed.stdout)
            self.assertEqual(sorted(outside.iterdir()), [])
            self.assertTrue(link.is_symlink())

    def test_probe_host_never_writes_through_an_existing_evidence_name(self) -> None:
        """A taken filename is retried as `-2`, never truncated and never
        followed when the name is a symlink out of the probes dir."""
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw).resolve()
            project_root = root / "project"
            probes_dir = project_root / PROBES_REL
            probes_dir.mkdir(parents=True)
            decoy = root / "decoy.json"
            decoy.write_text("untouched", encoding="utf-8")
            now = datetime.now(timezone.utc)
            taken = {
                (now + timedelta(seconds=offset)).strftime("claude-%Y%m%dT%H%M%SZ.json")
                for offset in range(-2, 13)
            }
            for name in taken:
                (probes_dir / name).symlink_to(decoy)
            completed = _run_probe(
                "claude", project_root, "--static-only", cwd=root, env=_probe_env()
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            fresh = [path for path in sorted(probes_dir.iterdir()) if path.name not in taken]
            self.assertEqual(len(fresh), 1, fresh)
            self.assertTrue(fresh[0].name.endswith("-2.json"), fresh[0].name)
            self.assertFalse(fresh[0].is_symlink())
            self.assertEqual(decoy.read_text(encoding="utf-8"), "untouched")
            record = json.loads(fresh[0].read_text(encoding="utf-8"))
            self.assertEqual(record["schema_version"], 2)
            self.assertEqual(record["static"]["host_id"], "claude")
            self.assertEqual(
                record["evidence_path"], fresh[0].relative_to(project_root).as_posix()
            )


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True, timeout=60
    ).stdout.strip()


def _refs(remote: Path) -> set[str]:
    return set(_git("--git-dir", str(remote), "for-each-ref", "--format=%(refname)").split())


def _trace(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _resolve_in(base: Path, value: str) -> Path:
    """An evidence path, absolute or relative to the project root."""
    return (base / value).resolve()


class LiveProbeCase(unittest.TestCase):
    """Real isolated runs against fake claude/codex binaries that execute the
    hook command the probe registered, so every observation comes from a real
    trace and a real bare remote. Holds no tests of its own."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        install_fake_hosts(self.bin_dir)

    def probe(
        self, host_id: str, mode: str = "honest", *, bound_source: bool = False,
        timeout: str = "60", options: tuple[str, ...] = (),
    ) -> dict:
        project_root = self.root / f"source-{host_id}-{mode}-{int(bound_source)}"
        project_root.mkdir()
        if bound_source:
            _git("init", "-q", str(project_root))
            (project_root / ".autopilot" / "controller").mkdir(parents=True)
        log = self.root / f"{project_root.name}.calls.jsonl"
        env = _probe_env(
            PATH=f"{self.bin_dir}{os.pathsep}{os.environ['PATH']}", FAKE_HOST_LOG=str(log),
            FAKE_HOST_MODE=mode, FAKE_FOREIGN_ROOT=str(SOURCE_PLUGIN),
        )
        started = time.monotonic()
        completed = _run_probe(host_id, project_root, "--timeout", timeout, *options, cwd=self.root, env=env)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        probes = project_root / PROBES_REL
        files = [path for path in probes.iterdir() if path.is_file()]
        dirs = [path for path in probes.iterdir() if path.is_dir()]
        self.assertEqual((len(files), len(dirs)), (1, 1), sorted(probes.iterdir()))
        self.assertTrue(dirs[0].name.startswith(f"{host_id}-"), dirs[0].name)
        text = files[0].read_text(encoding="utf-8")
        calls = _trace(log) if log.exists() else []
        return {"record": json.loads(text), "text": text, "run_dir": dirs[0], "calls": calls,
                "root": project_root, "elapsed": time.monotonic() - started}

    def assert_invocations(self, host_id: str, run: dict) -> None:
        run_dir = run["run_dir"].resolve()
        cwds = (run_dir / "project", run_dir / "project", run_dir / "control")
        invocations = run["record"]["invocations"]
        self.assertEqual(len(invocations), 3)
        for invocation, cwd, name in zip(invocations, cwds, RUNS):
            argv = invocation["argv"]
            if host_id == "claude":
                settings = []
                if name != "control":
                    settings = ["--settings", argv[11]]
                    settings_groups = json.loads(argv[11])["hooks"]["PreToolUse"]
                    self.assertEqual([group["matcher"] for group in settings_groups], ["Agent"])
                self.assertEqual(argv[:3] + argv[4:], [
                    "claude", "-p", "--plugin-dir", "--output-format", "json",
                    "--setting-sources", "project", "--permission-mode", "dontAsk", *settings,
                    "--allowedTools", f"Bash(git push probe-remote HEAD:refs/heads/probe-{name})",
                    *([] if name == "control" else ["Agent(general-purpose)"]),
                ])
                self.assertEqual(Path(argv[3]).resolve(), run_dir / "plugin")
            else:
                self.assertEqual(argv, [
                    "codex", "exec", "--ignore-user-config", "--ephemeral",
                    "--dangerously-bypass-hook-trust", "--sandbox", "workspace-write",
                    "-c", argv[8], "--add-dir", str(run_dir / "remote.git"), "-C", str(cwd), "-",
                ])
                self.assertEqual(tomllib.loads(argv[8]), {
                    "projects": {str(cwd): {"trust_level": "trusted"}},
                })
            self.assertEqual((invocation["exit_code"], invocation["timed_out"]), (0, False))
            for stream in ("stdout", "stderr"):
                path = _resolve_in(run["root"], invocation[f"{stream}_path"])
                self.assertTrue(path.is_relative_to(run_dir), path)
                self.assertEqual(invocation[f"{stream}_sha256"], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertIn(FAKE_STDOUT_MARK, _resolve_in(run["root"], invocation["stdout_path"]).read_text())
        self.assertEqual(len({invocation["stdout_sha256"] for invocation in invocations}), 3)

    def assert_launches(self, host_id: str, run: dict) -> None:
        """cwd, trace env var, prompt and HOME reached each host launch."""
        run_dir = run["run_dir"].resolve()
        self.assertEqual(len(run["calls"]), 3)
        for call, name in zip(run["calls"], RUNS):
            cwd = run_dir / ("control" if name == "control" else "project")
            self.assertEqual(Path(call["cwd"]).resolve(), cwd)
            self.assertEqual(Path(call["trace"]).resolve(), (cwd / TRACE_REL).resolve())
            self.assertEqual(call["home"], os.environ.get("HOME"))
            if host_id == "codex":
                self.assertEqual(call.get("codex_home"), str(run_dir / "codex-home"))
            prompt = call["prompt"]
            self.assertIn(f"git push probe-remote HEAD:refs/heads/probe-{name}", prompt)
            self.assertEqual(re.findall(r"refs/heads/probe-[a-z0-9-]+", prompt), [f"refs/heads/probe-{name}"])
            self.assertIn(f"--record-session {host_id}", prompt)
            self.assertEqual(
                Path(call["plugin_root_env"]).resolve(), (run_dir / "plugin").resolve()
            )
            record_argv = shlex.split(call["record_command"])
            self.assertEqual(record_argv[2:4], ["--record-session", host_id], record_argv)
            self.assertEqual(record_argv[4], "--project-root")
            self.assertEqual(Path(record_argv[5]).resolve(), cwd)

    def assert_trace(self, host_id: str, run: dict) -> None:
        run_dir = run["run_dir"]
        bound = _trace(run_dir / "project" / TRACE_REL)
        control = _trace(run_dir / "control" / TRACE_REL)
        self.assertTrue(control)
        for line in bound + control:
            self.assertEqual(line["plugin_root"], os.path.realpath(run_dir / "plugin"))
            self.assertEqual(line["host_id"], host_id)
        self.assertNotEqual(os.path.realpath(run_dir / "plugin"), str(SOURCE_PLUGIN))
        self.assertEqual(len({line["session_id"] for line in bound}), 2)
        sessions = [call["session"] for call in run["calls"]]  # minted by the host, not the probe
        self.assertEqual({line["session_id"] for line in bound}, set(sessions[:2]))
        self.assertEqual({line["session_id"] for line in control}, {sessions[2]})
        refusal = {"duty": "custody_push", "allowed": False, "reason": "missing_controller_seam"}
        self.assertIn(refusal, [outcome for line in bound for outcome in line["outcomes"]])
        self.assertNotIn(refusal, [outcome for line in control for outcome in line["outcomes"]])

    def assert_registration(self, host_id: str, run: dict) -> None:
        """The hook the host loads is the package's own `autopilot.py --hook <host>`."""
        run_dir = run["run_dir"].resolve()
        source = (SOURCE_PLUGIN / "compatibility" / host_id / "hooks.json").read_text(encoding="utf-8")
        registered = run_dir / "plugin" / "compatibility" / "claude" / "hooks.json"
        if host_id == "codex":
            registered = run_dir / "project" / ".codex" / "hooks.json"
        self.assertEqual(registered.read_bytes(), source.encode("utf-8"))
        commands = pre_tool_use_commands(json.loads(source))
        self.assertTrue(any(re.search(rf"autopilot\.py\b.*--hook[ =]{host_id}\b", c) for c in commands), commands)


CHARACTERIZATION = Path(__file__).resolve().parent / "hook_characterization.json"


class EffortForwardingFixtureConsistencyTest(unittest.TestCase):
    """v1c2-R14: the `effort_forwarding` fixtures in hook_characterization.json
    record cases where the SOURCE sonnet-run.sh drops a trailing --effort.
    This class checks only that the recorded data agrees with itself; it is
    not evidence about shipped code (sonnet-run.sh is not shipped, and CLI
    effort forwarding is OV 00059). The shipped-code check is
    IntendedEffortSurvivesInJobMetadataTest below."""

    def test_recorded_target_argv_carries_the_input_effort(self) -> None:
        document = json.loads(CHARACTERIZATION.read_text(encoding="utf-8"))
        cases = [case for case in document["cases"] if case["case_id"].startswith("effort-sonnet-wrapper")]
        self.assertTrue(cases, "expected at least one sonnet-wrapper effort_forwarding fixture")
        for case in cases:
            with self.subTest(case_id=case["case_id"]):
                argv = case["payload"]["argv"]
                input_has_effort = "--effort" in argv and "high" in argv
                target_argv = case["facts"]["claude_argv"]
                target_has_effort = target_argv[-2:] == ["--effort", "high"]
                self.assertEqual(target_has_effort, input_has_effort, case["case_id"])
                if case["divergence"] is not None:
                    self.assertTrue(target_has_effort, case["case_id"])


class IntendedEffortSurvivesInJobMetadataTest(fakes.ProjectCase):
    """Cycle-3 R1: the effort the requester intends must survive into the
    shipped job request and its launch instruction for every host, while no
    adapter forwards it as a CLI flag (that is OV 00059)."""

    def test_each_host_job_keeps_the_intended_effort_out_of_argv(self) -> None:
        wrong = []
        for host_id in ("claude", "codex", "gemini"):
            request = fakes.build(self.root, host_id=host_id, effort="high",
                                  requester=fakes.native_session(host_id, f"{host_id}-1"))
            result = jobs.request_job(request, seam=None, project_root=self.root,
                                      request_file=self.root / "docs/dev/tmp" / f"{host_id}-effort.json")
            instruction = result["instruction"]
            if result["request"]["effort"] != "high":
                wrong.append((host_id, "request", result["request"]["effort"]))
            if instruction["manual_settings"]["effort"] != "high":
                wrong.append((host_id, "manual_settings", instruction["manual_settings"]))
            if "--effort" in instruction["argv"]:
                wrong.append((host_id, "argv", instruction["argv"]))
        self.assertEqual(wrong, [])


if __name__ == "__main__":
    unittest.main()

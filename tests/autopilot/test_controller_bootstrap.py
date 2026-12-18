"""Bootstrap, snapshot, parsing and replay through the public controller CLI,
plus in-process tests of the lock-free inspections a concurrent bootstrap races."""

from __future__ import annotations

import concurrent.futures
import errno
import fcntl
import json
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

from controller_cli_support import (
    CONTRACT,
    MAIN,
    ControllerCLITest,
    canonical,
    cli,
    existing_request,
    fresh_request,
    private_path,
    project_id,
    strict_json,
    tree,
)

sys.path.insert(0, str(MAIN.parent))

# Fix-only names (StateLinkCountError, retry_link_count) are reached through
# `store` at call time, so this module still collects on the pre-fix code and
# a fail-first replay shows the race tests red there.
from autopilot_state import actors, paths, store
from autopilot_state.store import StateIOError

# Longer than the fixed one-second retry window this replaced, so the CLI
# replay test proves the wait follows the writer's lock rather than a timer.
WRITER_HOLD_SECONDS = 1.5


class ControllerBootstrapTest(ControllerCLITest):
    def test_absent_snapshot_uses_selected_root_and_creates_nothing(self) -> None:
        for name in ("project", "project-extra"):
            root = self.base / name
            root.mkdir(exist_ok=True)
            before = tree(root)
            completed = cli(["--json", "snapshot", "--project-root", str(root)],
                            cwd=self.base)
            response = self.response(completed, revision=0)
            expected = {"project_id": project_id(root), "workflow_id": None,
                        "lease_epoch": 0, "owner": None, "health": "absent"}
            for key, value in expected.items():
                self.assertEqual(response["result"][key], value)
            self.assertEqual(tree(root), before)
        self.assertNotEqual(project_id(self.root), project_id(root))

    def test_bootstrap_publishes_one_private_operator_state_and_receipt(self) -> None:
        results = []
        secrets = []
        for name in ("project", "project-extra"):
            self.root = self.base / name
            self.root.mkdir(exist_ok=True)
            request, response = self.open(f"open-{name}")
            self.assertEqual(set(self.state()["receipts"]), {request["request_id"]})
            self.assert_private()
            results.append(response["result"])
            secrets.append(json.loads(Path(response["result"]["actor_file"])
                                      .read_bytes())["secret"])
        self.assertNotEqual(results[0]["workflow_id"], results[1]["workflow_id"])
        self.assertNotEqual(results[0]["actor_id"], results[1]["actor_id"])
        self.assertNotEqual(results[0]["actor_file"], results[1]["actor_file"])
        self.assertNotEqual(secrets[0], secrets[1])

    def test_archiving_controller_allows_new_identities_at_the_same_project_path(self) -> None:
        _, first = self.open("open-before-archive")
        private = private_path(self.root)
        original = tree(private)
        old_secret = json.loads(Path(first["result"]["actor_file"]).read_bytes())["secret"]
        archive = private.with_name("archive-" + first["result"]["workflow_id"])
        private.rename(archive)
        self.assertEqual(tree(archive), original)
        self.assertFalse(private.exists())
        request, second = self.open("open-after-archive")
        for field in ("workflow_id", "actor_id"):
            self.assertNotEqual(first["result"][field], second["result"][field])
        self.assertEqual(self.state()["project_id"], project_id(self.root))
        new_secret = json.loads(Path(second["result"]["actor_file"]).read_bytes())["secret"]
        self.assertNotEqual(old_secret, new_secret)
        self.assertEqual(set(self.state()["receipts"]), {request["request_id"]})
        self.assertEqual(tree(archive), original)

    def test_lost_ack_replay_returns_exact_response_and_preserves_all_bytes(self) -> None:
        request, original = self.open("open-é")
        before = tree(self.root)
        replay = self.response(self.apply(request, raw=json.dumps(
            request, ensure_ascii=True, indent=2).encode()), revision=0)
        self.assertEqual(replay, original)
        self.assertEqual(tree(self.root), before)
        changed = dict(request, request_id="open-é-extra")
        self.response(self.apply(changed), "revision_conflict", revision=0)
        self.assertEqual(tree(self.root), before)
        changed["request_id"] = "open-e\u0301"
        self.response(self.apply(changed), "revision_conflict", revision=0)
        self.assertEqual(tree(self.root), before)

    def test_existing_open_requires_authentication_and_records_exact_receipts(self) -> None:
        fresh, opened = self.open()
        actor = Path(opened["result"]["actor_file"])
        for index, request_id in enumerate(("existing-alpha", "existing-beta")):
            request = existing_request(self.root, opened["result"], request_id, index)
            before = tree(self.root)
            self.response(self.apply(request), "wrong_binding", revision=index)
            self.assertEqual(tree(self.root), before)
            completed = self.response(self.apply(request, actor), revision=index + 1)
            self.assertEqual(completed["result"], opened["result"])
            state = self.state()
            self.assertIsNone(state["owner"])
            self.assertEqual(state["lease_epoch"], 0)
            self.assertEqual(state["receipts"][request_id]["response"], completed)
            unchanged = tree(self.root)
            self.assertEqual(self.response(self.apply(request, actor)), completed)
            self.assertEqual(tree(self.root), unchanged)
        self.assertEqual(self.response(self.apply(fresh)), opened)
        self.assertEqual(len(self.state()["receipts"]), 3)

    def test_recorded_request_changes_and_stale_new_requests_do_not_write(self) -> None:
        _, opened = self.open()
        actor = Path(opened["result"]["actor_file"])
        request = existing_request(self.root, opened["result"], "existing-alpha")
        self.response(self.apply(request, actor), revision=1)
        before = tree(self.root)
        changed = dict(request, expected_revision=1)
        self.response(self.apply(changed, actor), "invalid_request", revision=1)
        self.assertEqual(tree(self.root), before)
        stale = dict(request, request_id="existing-alpha-extra")
        self.response(self.apply(stale, actor), "revision_conflict", revision=1)
        self.assertEqual(tree(self.root), before)
        changed = dict(request, payload={"extra": "untrusted-value"})
        self.response(self.apply(changed, actor), "invalid_request", revision=1)
        self.assertEqual(tree(self.root), before)

    def test_wrong_project_workflow_actor_epoch_and_job_never_change_bytes(self) -> None:
        _, opened = self.open()
        result = opened["result"]
        actor = Path(result["actor_file"])
        request = existing_request(self.root, result, "existing-alpha")
        before = tree(self.root)
        variants = [("project_id", "0" * 64),
                    ("workflow_id", result["workflow_id"] + "-extra"),
                    ("actor_id", result["actor_id"] + "-extra"),
                    ("lease_epoch", 1), ("lease_epoch", 2),
                    ("job_id", "job-alpha"), ("job_id", "job-alpha-extra")]
        for key, value in variants:
            with self.subTest(key=key, value=value):
                self.response(self.apply(dict(request, **{key: value}), actor),
                              "wrong_binding", revision=0)
                self.assertEqual(tree(self.root), before)
        self.response(self.apply(request, actor), revision=1)

    def test_strict_envelope_rejections_happen_before_store_creation(self) -> None:
        request = fresh_request(self.root)
        variants = [{}, [], None, dict(request, extra="untrusted-value"),
                    dict(request, payload={"unknown": True}),
                    dict(request, protocol_major=True),
                    dict(request, expected_revision=True),
                    dict(request, expected_revision=-1),
                    dict(request, lease_epoch=False),
                    dict(request, request_id=""),
                    dict(request, request_id="x" * 257),
                    dict(request, request_id="é" * 129),
                    dict(request, operation="workflow.open-extra"),
                    dict(request, operation="prefix-workflow.open")]
        variants += [{key: value for key, value in request.items() if key != field}
                     for field in request]
        for variant in variants:
            with self.subTest(variant=variant):
                completed = self.apply(variant)
                self.response(completed, "invalid_request", revision=0)
                self.assertNotIn(b"untrusted-value", completed.stdout + completed.stderr)
                self.assertEqual(tree(self.root), {})
        mismatches = [("expected_revision", 1, "invalid_request"),
                      ("expected_revision", 2, "invalid_request"),
                      ("actor_id", "actor-prefix", "invalid_request"),
                      ("actor_id", "actor-prefix-extra", "invalid_request")]
        for key, value, error in mismatches:
            with self.subTest(key=key, value=value):
                self.response(self.apply(dict(request, **{key: value})), error, revision=0)
                self.assertEqual(tree(self.root), {})
        self.response(self.apply(dict(request, protocol_major=2)),
                      "incompatible_contract", revision=0)
        self.assertEqual(tree(self.root), {})

    def test_strict_json_rejects_duplicate_nonfinite_utf8_trailing_and_deep_input(self) -> None:
        request = fresh_request(self.root)
        encoded = canonical(request)
        variants = [b"", b"{", b"[]", encoded + b" {}", b"\xff",
                    encoded[:-1] + b',"request_id":"different"}',
                    encoded.replace(b'"expected_revision":0', b'"expected_revision":NaN'),
                    encoded.replace(b'"expected_revision":0', b'"expected_revision":Infinity'),
                    encoded.replace(b'"expected_revision":0',
                                    b'"expected_revision":' + b"9" * 641),
                    b"[" * 33 + b"0" + b"]" * 33]
        for raw in variants:
            with self.subTest(raw=raw[:80]):
                self.response(self.apply(request, raw=raw), "invalid_request", revision=0)
                self.assertEqual(tree(self.root), {})

    def test_request_byte_and_utf8_identity_limits_accept_the_exact_boundary(self) -> None:
        request = fresh_request(self.root, "é" * 128)
        encoded = canonical(request)
        raw = encoded + b" " * (2097152 - len(encoded))
        response = self.response(self.apply(request, raw=raw), revision=0)
        self.assert_open_consistent(request, response)
        before = tree(self.root)
        for excess in (1, 2, 65, 1048576, 2097152):
            with self.subTest(excess=excess):
                self.response(self.apply(request, raw=raw + b" " * excess),
                              "invalid_request", revision=0)
                self.assertEqual(tree(self.root), before)

    def test_request_identity_utf8_limit_applies_to_varied_ascii_and_multibyte_values(self) -> None:
        positives = ["z" * 256, "π" * 128, "w" * 250 + "字" * 2]
        negatives = ["z" * 257, "z" * 258, "ø" * 130, "a" * 255 + "é",
                     "🧪" * 65, "w" * 251 + "字" * 2, "long-prefix-" * 40]
        for index, request_id in enumerate(positives):
            self.root = self.base / f"identity-{index}"
            self.root.mkdir()
            self.assertEqual(len(request_id.encode()), 256)
            request, opened = self.open(request_id)
            actor = Path(opened["result"]["actor_file"])
            before = tree(self.root)
            for invalid in negatives:
                with self.subTest(valid=index, invalid=invalid[:12]):
                    malformed = existing_request(self.root, opened["result"], invalid)
                    self.response(self.apply(malformed, actor), "invalid_request", revision=0)
                    self.assertEqual(tree(self.root), before)
            self.assertEqual(self.response(self.apply(request)), opened)

    def test_unknown_operation_names_never_alias_workflow_open(self) -> None:
        operations = ["workflow.open-suffix", "workflow.open.extra", "workflow.opened",
                      "workflow.open/extra", "workflow.open-extra-extra",
                      "workflow.open\u0000suffix", "prefix.workflow.open", "WORKFLOW.OPEN"]
        request = fresh_request(self.root)
        for operation in operations:
            with self.subTest(operation=operation):
                self.response(self.apply(dict(request, operation=operation)),
                              "invalid_request", revision=0)
                self.assertEqual(tree(self.root), {})
        _, opened = self.open()
        actor = Path(opened["result"]["actor_file"])
        request = existing_request(self.root, opened["result"], "existing-unknown")
        before = tree(self.root)
        for operation in operations:
            with self.subTest(existing=operation):
                self.response(self.apply(dict(request, operation=operation), actor),
                              "invalid_request", revision=0)
                self.assertEqual(tree(self.root), before)

    def test_contract_without_project_root_matches_public_metadata_and_current_scope(self) -> None:
        before = tree(self.root)
        completed = cli(["--json", "contract"], cwd=self.root)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors="replace"))
        self.assertLessEqual(len(completed.stdout), 16777216)
        declared = strict_json(completed.stdout)
        self.assertEqual(set(declared), {"protocol_major", "package_version",
                         "schema_digest", "fixture_digest", "operations", "capabilities"})
        self.assertIs(type(declared["protocol_major"]), int)
        self.assertEqual(declared["protocol_major"], 1)
        manifest = json.loads((CONTRACT.parents[1] / "plugin.json").read_bytes())
        self.assertIsInstance(declared["package_version"], str)
        version, separator, build = declared["package_version"].partition("+")
        self.assertEqual(version, manifest["version"])
        if separator:
            self.assertTrue(build)
        for field in ("schema_digest", "fixture_digest"):
            self.assertIsInstance(declared[field], str)
            self.assertRegex(declared[field], r"^[a-f0-9]{64}$")
        schema = json.loads((CONTRACT / "workflow-v1.json").read_bytes())["x-controller"]
        self.assertIsInstance(declared["operations"], list)
        self.assertTrue(all(isinstance(value, str) for value in declared["operations"]))
        self.assertEqual(len(declared["operations"]), len(set(declared["operations"])))
        self.assertIn("workflow.open", declared["operations"])
        self.assertEqual(set(declared["operations"]), set(schema["implemented_operations"]))
        self.assertIsInstance(declared["capabilities"], list)
        self.assertEqual(declared["capabilities"], schema["capabilities"])
        self.assertEqual(declared["capabilities"], [
            "workflow.core.v1", "workflow.lifecycle.v1", "workflow.tasks.v1",
            "workflow.policy.v1", "workflow.jobs.v1", "workflow.reviews.v1",
            "workflow.verification.v1"])
        self.assertEqual(tree(self.root), before)

    def test_reserved_operations_reject_without_receipts_or_credentials(self) -> None:
        _, opened = self.open()
        actor = Path(opened["result"]["actor_file"])
        schema = json.loads((CONTRACT / "workflow-v1.json").read_bytes())
        before = tree(self.root)
        for operation in schema["x-controller"]["reserved_operations"]:
            request = existing_request(self.root, opened["result"], operation)
            request["operation"] = operation
            self.response(self.apply(request, actor), "missing_capability", revision=0)
            self.assertEqual(tree(self.root), before)

    def test_snapshot_reveals_named_metadata_without_credential_or_receipt_material(self) -> None:
        _, opened = self.open()
        actor = Path(opened["result"]["actor_file"])
        request = existing_request(self.root, opened["result"], "existing-private-id")
        self.response(self.apply(request, actor), revision=1)
        before = tree(self.root)
        completed = cli(["--json", "snapshot", "--project-root", str(self.root)])
        response = self.response(completed, revision=1)
        result = response["result"]
        for key in ("workflow_id", "lease_epoch"):
            self.assertEqual(result[key], opened["result"][key])
        self.assertEqual(result["project_id"], project_id(self.root))
        self.assertIsNone(result["owner"])
        credential = json.loads(actor.read_bytes())
        for forbidden in (credential["secret"], "secret_digest", "request_digest",
                          request["request_id"], "authorizing_actor"):
            self.assertNotIn(forbidden.encode(), completed.stdout + completed.stderr)
        for receipt in self.state()["receipts"].values():
            self.assertNotIn(receipt["request_digest"].encode(), completed.stdout)
        self.assertEqual(tree(self.root), before)

    def test_snapshot_waits_for_existing_exclusive_lock(self) -> None:
        self.open()
        lock = private_path(self.root) / "state.json.lock"
        arguments = [sys.executable, str(MAIN), "--json", "snapshot",
                     "--project-root", str(self.root)]
        with lock.open("rb") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            process = subprocess.Popen(arguments, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE)
            try:
                with self.assertRaises(subprocess.TimeoutExpired):
                    process.communicate(timeout=0.3)
                fcntl.flock(handle, fcntl.LOCK_UN)
                stdout, stderr = process.communicate(timeout=30)
                self.response(subprocess.CompletedProcess(arguments, process.returncode,
                                                          stdout, stderr), revision=0)
            finally:
                if process.poll() is None:
                    process.kill()
                    process.communicate(timeout=30)

    def test_concurrent_bootstrap_has_one_workflow_and_replays_same_request(self) -> None:
        request = fresh_request(self.root)
        path = self.write_request(request)
        arguments = ["--json", "apply", "--project-root", str(self.root),
                     "--request", str(path)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(lambda _: cli(arguments), range(4)))
        responses = [self.response(outcome, revision=0) for outcome in outcomes]
        self.assertEqual(responses, [responses[0]] * 4)
        self.assert_open_consistent(request, responses[0])
        self.assertEqual(len(self.state()["receipts"]), 1)

    def test_concurrent_distinct_bootstrap_requests_have_exactly_one_winner(self) -> None:
        requests = [fresh_request(self.root, name) for name in ("open-a", "open-a-extra")]
        paths = [self.write_request(request) for request in requests]
        arguments = [["--json", "apply", "--project-root", str(self.root),
                      "--request", str(path)] for path in paths]
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(cli, arguments))
        self.assertEqual(sorted(outcome.returncode for outcome in outcomes), [0, 1])
        winner = next(index for index, outcome in enumerate(outcomes)
                      if outcome.returncode == 0)
        success = self.response(outcomes[winner], revision=0)
        self.response(outcomes[1 - winner], "revision_conflict", revision=0)
        self.assert_open_consistent(requests[winner], success)
        self.assertEqual(set(self.state()["receipts"]), {requests[winner]["request_id"]})

    def test_credentials_reject_wrong_permissions_symlinks_hardlinks_and_secrets(self) -> None:
        _, opened = self.open()
        actor = Path(opened["result"]["actor_file"])
        request = existing_request(self.root, opened["result"], "existing-alpha")
        original = actor.read_bytes()
        credential = json.loads(original)
        copied = self.base / "copy.json"
        variants = [{**credential, "secret": "SENTINEL-UNTRUSTED-SECRET"},
                    {**credential, "extra": "SENTINEL-UNTRUSTED-SECRET"}]
        mismatches = [("actor_id", credential["actor_id"] + "-extra"),
                      ("project_id", "0" * 64),
                      ("workflow_id", credential["workflow_id"] + "-extra"),
                      ("role", "owner"), ("role", "job"), ("lease_epoch", 1),
                      ("lease_epoch", 2), ("native_session_id", "session-alpha"),
                      ("native_session_id", "session-alpha-extra")]
        variants += [dict(credential, **{key: value}) for key, value in mismatches]
        for credential in variants:
            copied.write_bytes(canonical(credential))
            copied.chmod(0o600)
            self.assert_credential_rejected(request, copied)
        copied.write_bytes(original)
        copied.chmod(0o644)
        self.assert_credential_rejected(request, copied)
        copied.unlink()
        copied.symlink_to(actor)
        self.assert_credential_rejected(request, copied)
        copied.unlink()
        os.link(actor, copied)
        self.assert_credential_rejected(request, copied)
        copied.unlink()
        self.assertEqual(actor.read_bytes(), original)
        self.response(self.apply(request, actor), revision=1)

    def assert_credential_rejected(self, request: dict, actor: Path) -> None:
        before = tree(self.root)
        completed = self.apply(request, actor)
        self.response(completed, "wrong_binding", revision=0)
        self.assertNotIn(b"SENTINEL-UNTRUSTED-SECRET", completed.stdout + completed.stderr)
        self.assertEqual(tree(self.root), before)

    def test_private_ignores_cover_state_credentials_and_sibling_archives(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.root)], timeout=30, check=True,
                       capture_output=True)
        _, opened = self.open()
        self.assert_private()
        for parent in (self.root / ".autopilot", private_path(self.root)):
            self.assertEqual((parent / ".gitignore").read_bytes(), b"*\n")
            self.assertEqual((parent / ".gitignore").stat().st_mode & 0o777, 0o600)
        paths = [".autopilot/controller/state.json", ".autopilot/controller/state.json.bak",
                 str(Path(opened["result"]["actor_file"]).relative_to(self.root)),
                 ".autopilot/archive-workflow/state.json"]
        checked = subprocess.run(["git", "check-ignore", "--", *paths], cwd=self.root,
                                 timeout=30, capture_output=True, check=False)
        self.assertEqual(checked.returncode, 0)
        self.assertEqual(checked.stdout.decode().splitlines(), paths)

    def test_argument_misuse_exits_two_without_echoing_untrusted_values(self) -> None:
        self.assertTrue(MAIN.is_file(), "public controller CLI is unavailable")
        for arguments in (["--json", "apply"], ["--json", "snapshot"],
                          ["--json", "SENTINEL-UNTRUSTED-ARGUMENT"]):
            completed = cli(arguments, cwd=self.root)
            self.assertEqual(completed.returncode, 2)
            self.assertNotIn(b"SENTINEL-UNTRUSTED-ARGUMENT",
                             completed.stdout + completed.stderr)
            self.assertEqual(tree(self.root), {})


    def bootstrapped_state(self) -> Path:
        self.response(self.apply(fresh_request(self.root)), revision=0)
        return private_path(self.root) / "state.json"

    def hold_lock_while_linked(self) -> tuple[Path, object]:
        """Act as a winner mid-publish: hold LOCK_EX on state.json.lock and
        give state.json a second name; return the alias and the lock handle.

        Interleaving: the winner holds LOCK_EX on state.json.lock in
        protocol.apply and reaches StateStore._initialize_locked (via
        actors.finish_bootstrap). Its create-only StateStore._replace_bytes
        does os.link(temp, state.json) and only then os.unlink(temp), so
        st_nlink is 2 in between. A
        loser runs resolve_project_root and PrivateLayout.__enter__ lock-free
        at the top of protocol.apply (protocol.py:609-610). Before the fix it
        saw st_nlink 2 at paths._inspect_path (paths.py:49 stat, paths.py:62
        fstat), at the re-check in paths._resolve_project_root_once
        (paths.py:98), or at actors.PrivateLayout._regular (actors.py:179),
        raised StateIOError, and protocol.execute (protocol.py:697) mapped it
        to recovery_required."""
        state = private_path(self.root) / "state.json"
        alias = state.with_name(".state.json.autopilot-transient.tmp")
        handle = state.with_name("state.json.lock").open("rb")
        self.addCleanup(handle.close)
        fcntl.flock(handle, fcntl.LOCK_EX)
        os.link(state, alias)
        return alias, handle

    def finish_publish_when_seen(self, alias: Path, handle: object) -> list:
        """The first time the reader's probe finds the writer, unlink the
        alias and then release the lock, in the order a real publication
        does. Return the list that records that probe, so a test proves the
        reader waited on the writer rather than racing a timer."""
        real = store.share_lock_unless_writer
        seen: list = []

        def probe(lock: Path) -> int | None:
            result = real(lock)
            if result is None and not seen:
                seen.append(lock)
                alias.unlink()
                fcntl.flock(handle, fcntl.LOCK_UN)
            return result

        patcher = mock.patch.object(store, "share_lock_unless_writer", probe)
        patcher.start()
        self.addCleanup(patcher.stop)
        return seen

    def spy_on_probe(self) -> mock.MagicMock:
        """Record every lock probe; a probe runs only after an inspection
        raised StateLinkCountError."""
        patcher = mock.patch.object(store, "share_lock_unless_writer",
                                    wraps=store.share_lock_unless_writer)
        spy = patcher.start()
        self.addCleanup(patcher.stop)
        return spy

    def report_two_links_once(self, name: str,
                              matches: Callable[[tuple, dict], bool]) -> list:
        """Patch os.<name> so its first matching call on state.json's inode
        reports st_nlink 2, as a concurrent create-only publish would.
        Return the list that records the injected call."""
        inode = (private_path(self.root) / "state.json").stat().st_ino
        real = getattr(os, name)
        injected: list = []

        def fake(*args: object, **kwargs: object) -> os.stat_result:
            info = real(*args, **kwargs)
            if not injected and info.st_ino == inode and matches(args, kwargs):
                injected.append(args)
                values = list(info)
                values[stat.ST_NLINK] = 2
                return os.stat_result(values)
            return info

        patcher = mock.patch.object(os, name, fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        return injected

    def test_bootstrap_race_never_reports_recovery_required_in_resolve_project_root(
            self) -> None:
        """A loser's lock-free root inspection waits for the publishing writer
        (see hold_lock_while_linked), however long it holds the lock."""
        self.bootstrapped_state()
        alias, handle = self.hold_lock_while_linked()
        seen = self.finish_publish_when_seen(alias, handle)
        self.assertEqual(paths.resolve_project_root(self.root), self.root.resolve())
        self.assertEqual(len(seen), 1)
        self.assertFalse(alias.exists())

    def test_bootstrap_race_never_reports_recovery_required_in_private_layout(
            self) -> None:
        """A loser's lock-free private layout check waits for the publishing
        writer (see hold_lock_while_linked)."""
        self.bootstrapped_state()
        alias, handle = self.hold_lock_while_linked()
        seen = self.finish_publish_when_seen(alias, handle)
        with actors.PrivateLayout(self.root.resolve()) as layout:
            self.assertIn(layout.private, layout.directories)
        self.assertEqual(len(seen), 1)
        self.assertFalse(alias.exists())

    def test_cli_replay_waits_for_a_publishing_writer(self) -> None:
        """End to end: a second CLI caller of the accepted bootstrap request,
        started while a writer holds the lock mid-publish, replays the first
        response instead of answering recovery_required."""
        request = fresh_request(self.root)
        original = self.response(self.apply(request), revision=0)
        path = self.write_request(request)
        arguments = [sys.executable, str(MAIN), "--json", "apply",
                     "--project-root", str(self.root), "--request", str(path)]
        alias, handle = self.hold_lock_while_linked()
        process = subprocess.Popen(arguments, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE)
        try:
            with self.assertRaises(subprocess.TimeoutExpired):
                process.communicate(timeout=WRITER_HOLD_SECONDS)
            alias.unlink()
            fcntl.flock(handle, fcntl.LOCK_UN)
            stdout, stderr = process.communicate(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate(timeout=30)
        replay = self.response(subprocess.CompletedProcess(
            arguments, process.returncode, stdout, stderr), revision=0)
        self.assertEqual(replay, original)

    def test_transient_link_count_at_open_is_retried(self) -> None:
        """The fstat check after opening state.json (paths.py:62) retries."""
        self.bootstrapped_state()
        injected = self.report_two_links_once("fstat", lambda args, kwargs: True)
        probe = self.spy_on_probe()
        self.assertEqual(paths.resolve_project_root(self.root), self.root.resolve())
        self.assertEqual(len(injected), 1)
        probe.assert_called_once()

    def test_transient_link_count_at_final_recheck_is_retried(self) -> None:
        """The path re-check after every open (paths.py:98) retries; it is the
        only stat of state.json made without dir_fd."""
        self.bootstrapped_state()
        injected = self.report_two_links_once(
            "stat", lambda args, kwargs: kwargs.get("dir_fd") is None)
        probe = self.spy_on_probe()
        self.assertEqual(paths.resolve_project_root(self.root), self.root.resolve())
        self.assertEqual(len(injected), 1)
        probe.assert_called_once()

    def test_state_without_lock_still_requires_recovery(self) -> None:
        """PRD error case: a state file with no lock and no running winner is
        not replayed; it answers recovery_required and changes nothing."""
        state = self.bootstrapped_state()
        (state.parent / "state.json.lock").unlink()
        before = tree(self.root)
        self.response(self.apply(fresh_request(self.root)), error="recovery_required")
        self.assertEqual(tree(self.root), before)

    def test_persistent_extra_link_to_state_is_still_refused(self) -> None:
        """With no writer holding the lock, an extra link is refused at once."""
        state = self.bootstrapped_state()
        os.link(state, state.with_name("state-alias.json"))
        with mock.patch.object(store.time, "sleep",
                               side_effect=AssertionError("waited with no writer")):
            with self.assertRaises(store.StateLinkCountError):
                paths.resolve_project_root(self.root)
            with self.assertRaises(store.StateLinkCountError), \
                    actors.PrivateLayout(self.root.resolve()):
                pass
        completed = cli(["--json", "snapshot", "--project-root", str(self.root)],
                        cwd=self.base)
        self.response(completed, error="recovery_required")

    def test_inspection_under_its_own_state_lock_does_not_wait_on_itself(self) -> None:
        """A caller that holds the store lock is never told a writer holds it."""
        state = self.bootstrapped_state()
        os.link(state, state.with_name("state-alias.json"))
        raised: list = []

        def inspect_under_lock() -> None:
            with store.StateStore(state)._locked(exclusive=True):
                try:
                    paths.resolve_project_root(self.root)
                except StateIOError as error:
                    raised.append(error)

        worker = threading.Thread(target=inspect_under_lock, daemon=True)
        worker.start()
        worker.join(timeout=5)
        self.assertFalse(worker.is_alive(), "inspection waited on its own lock")
        self.assertEqual(len(raised), 1)


class RetryLinkCountTest(unittest.TestCase):
    def setUp(self) -> None:
        self.lock = Path(self.enterContext(tempfile.TemporaryDirectory())) / "lock"

    def test_wrong_count_without_a_writer_gets_one_more_run_then_raises(self) -> None:
        calls = []

        def action() -> None:
            calls.append(None)
            raise store.StateLinkCountError(f"call {len(calls)}")

        with self.assertRaisesRegex(store.StateLinkCountError, "call 2"):
            store.retry_link_count(action, self.lock, delay=0)
        self.assertEqual(len(calls), 2)

    def test_retries_while_a_writer_holds_the_lock(self) -> None:
        self.lock.touch()
        handle = self.lock.open("rb")
        self.addCleanup(handle.close)
        fcntl.flock(handle, fcntl.LOCK_EX)
        calls = []

        def action() -> str:
            calls.append(None)
            if len(calls) < 5:
                raise store.StateLinkCountError("transient")
            return "settled"

        self.assertEqual(store.retry_link_count(action, self.lock, delay=0), "settled")
        self.assertEqual(len(calls), 5)

    def test_probe_shares_the_lock_unless_a_writer_holds_it(self) -> None:
        self.lock.touch()
        handle = self.lock.open("rb")
        self.addCleanup(handle.close)
        fcntl.flock(handle, fcntl.LOCK_SH)
        descriptor = store.share_lock_unless_writer(self.lock)
        self.assertGreaterEqual(descriptor, 0)
        os.close(descriptor)
        fcntl.flock(handle, fcntl.LOCK_UN)
        fcntl.flock(handle, fcntl.LOCK_EX)
        self.assertIsNone(store.share_lock_unless_writer(self.lock))
        self.assertEqual(store.share_lock_unless_writer(self.lock.with_name("absent")), -1)

    def test_no_writer_can_publish_during_the_final_run(self) -> None:
        """The run that settles a wrong count holds LOCK_SH, so a writer that
        arrives after the probe cannot link state.json during it."""
        self.lock.touch()
        writer = self.lock.open("rb")
        self.addCleanup(writer.close)
        calls = []

        def action() -> str:
            calls.append(None)
            if len(calls) == 1:
                raise store.StateLinkCountError("transient")
            with self.assertRaises(BlockingIOError):
                fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return "settled"

        self.assertEqual(store.retry_link_count(action, self.lock, delay=0), "settled")
        self.assertEqual(len(calls), 2)
        fcntl.flock(writer, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_holding_one_state_lock_does_not_hide_a_writer_on_another(self) -> None:
        """An inspection made under project A's store lock still waits while a
        writer holds project B's lock."""
        own = Path(self.enterContext(tempfile.TemporaryDirectory()))
        os.chmod(own, 0o700)
        self.lock.touch()
        writer = self.lock.open("rb")
        self.addCleanup(writer.close)
        fcntl.flock(writer, fcntl.LOCK_EX)
        calls = []

        def action() -> str:
            calls.append(None)
            if len(calls) < 4:
                raise store.StateLinkCountError("transient")
            return "settled"

        with store.StateStore(own / "state.json")._locked(exclusive=True):
            self.assertEqual(store.retry_link_count(action, self.lock, delay=0), "settled")
        self.assertEqual(len(calls), 4)

    def test_probe_failure_other_than_absence_is_a_state_io_error(self) -> None:
        not_a_directory = self.lock.with_name("file")
        not_a_directory.touch()

        def action() -> None:
            raise store.StateLinkCountError("transient")

        with self.assertRaisesRegex(StateIOError, "state lock") as raised:
            store.retry_link_count(action, not_a_directory / "lock", delay=0)
        self.assertNotIsInstance(raised.exception, store.StateLinkCountError)

    def test_lock_probe_error_other_than_contention_is_a_state_io_error(self) -> None:
        self.lock.touch()

        def action() -> None:
            raise store.StateLinkCountError("transient")

        def flock(descriptor: int, operation: int) -> None:
            raise OSError(errno.ENOLCK, "no locks available")

        with mock.patch.object(store.fcntl, "flock", flock), \
                self.assertRaisesRegex(StateIOError, "state lock") as raised:
            store.retry_link_count(action, self.lock, delay=0)
        self.assertNotIsInstance(raised.exception, store.StateLinkCountError)

    def test_only_lock_contention_counts_as_a_writer(self) -> None:
        self.lock.touch()

        def fstat(descriptor: int) -> os.stat_result:
            raise BlockingIOError(errno.EAGAIN, "busy")

        with mock.patch.object(store.os, "fstat", fstat), \
                self.assertRaisesRegex(StateIOError, "state lock") as raised:
            store.share_lock_unless_writer(self.lock)
        self.assertIsInstance(raised.exception.__cause__, BlockingIOError)

    def test_interrupted_probe_closes_its_descriptor(self) -> None:
        self.lock.touch()
        opened: list[int] = []
        real_open = os.open

        def tracking_open(*args: object, **kwargs: object) -> int:
            opened.append(real_open(*args, **kwargs))
            return opened[-1]

        def flock(descriptor: int, operation: int) -> None:
            raise KeyboardInterrupt

        with mock.patch.object(store.os, "open", tracking_open), \
                mock.patch.object(store.fcntl, "flock", flock), \
                self.assertRaises(KeyboardInterrupt):
            store.share_lock_unless_writer(self.lock)
        self.assertEqual(len(opened), 1)
        with self.assertRaises(OSError):
            os.fstat(opened[0])


if __name__ == "__main__":
    unittest.main()

"""Script closure."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest

import pytest

import procedure_checks
from procedure_checks import marked_lines, portable_header, skill_is_gated

ROOT = Path(__file__).resolve().parents[2]
GATE_SIZE = 742
GATE_SHA = "2ea4600b2ec6756640e2e23a8d761160afc889c0a3c6af0caa6fac6d0edaec75"
SCRIPT = re.compile(r"(?:<plugin root>)?[A-Za-z0-9_./${}~+-]+\.(?:py|sh)\b")
COMMAND = re.compile(r"\b(?:python[23]?|bash|sh|pytest)(?:\s+-[A-Za-z]+)*$")
NAMED = set("""
await_reviewer_outputs.py card.py check_review_file.py
compute_mech_facts.py consolidate_findings.py detect_tautological_tests.py
fablectl.py fast_track_plan.py parse_review.py
record_dispatch.py render_prompt.py
""".split())


def source_text(p: Path) -> str:
    data = p.read_bytes()
    if p.name == "SKILL.md":
        end = data.index(b"\n---\n", 4) + 5
        if hashlib.sha256(data[end:end + GATE_SIZE]).hexdigest() == GATE_SHA:
            data = data[:end] + data[end + GATE_SIZE:]
    return data.decode()


def dependencies(pkg: Path) -> set[tuple[str, int, str]]:
    found = set()
    for p in sorted(p for p in pkg.rglob("*") if p.is_file()):
        src = p.relative_to(pkg).as_posix()
        try:
            lines = source_text(p).splitlines()
        except UnicodeDecodeError:
            continue
        worked = example = False
        for n, line in enumerate(lines, 1):
            if line.startswith("```"):
                example = not example if example else worked and line == "```markdown"
                worked = False
                continue
            if example:
                continue
            if line.strip():
                worked = line.strip() == "## A worked card"
            for match in SCRIPT.finditer(line):
                if re.search(r'"source_path"\s*:\s*"$', line[:match.start()]):
                    continue
                ref = match.group()
                prefix = line[:match.start()].rstrip("` ")
                cmd = (COMMAND.search(prefix)
                       or re.search(r"(?i)\b(?:run|invoke|execute|call)(?: the)?$", prefix)
                       or (match.start() and line[match.start() - 1] == "`"
                           and re.match(r"\s+(?:--|<|\$)", line[match.end():])))
                pos = sum(map(len, lines[:n-1])) + n - 1 + match.start()
                prose = next(s.group() for s in re.finditer(
                    r"(?s).+?(?:[.!?](?=\s)|\n\s*\n|$)", "\n".join(lines)) if s.start() <= pos < s.end())
                cite = (Path(ref).name.startswith("test_") or re.search(
                    r"decision model|does not use|hand-maintained model", prose))
                if cite and not cmd and "${CLAUDE_PLUGIN_ROOT}/" not in ref:
                    continue
                if ("${CLAUDE_PLUGIN_ROOT}/" in ref
                        or "/scripts/" in ref or ref.startswith("scripts/")
                        or cmd):
                    found.add((src, n, ref))
    return found


def inside(pkg: Path, ref: str) -> Path | None:
    p = pkg.parent.parent / ref
    return p if p.resolve().is_relative_to(pkg.resolve()) else None


def marked(package: Path, src: str, line: int) -> bool:
    """True when a section around the line opens with a marker that matches capabilities.json."""
    commands = json.loads((package / "contracts/capabilities.json").read_text())["commands"]
    availability = {command["id"]: command["availability"] for command in commands}
    markers = next((found for number, _, found in marked_lines(package / src) if number == line), ())
    return any(availability.get(command) == level != "local" for command, level in markers)


def closure_errors(package: Path, edges: list[dict]) -> list[str]:
    # An adapted SKILL.md no longer starts with the old gate; edges of every file of its skill match by destination_line,
    # except a procedure_checks.PENDING_ADAPTATION file, which matches by source_line like a file of a gated skill.
    pending = procedure_checks.PENDING_ADAPTATION
    adapted = {p.relative_to(package).as_posix() for skill in package.rglob("SKILL.md")
               if not skill_is_gated(skill.parent) for p in skill.parent.rglob("*")
               if p.is_file() and p.relative_to(skill.parent.parent).as_posix() not in pending}
    index, errors = {}, []
    for edge in edges:
        src = edge.get("source_path")
        line = edge.get("destination_line") if src in adapted else edge.get("source_line")
        if src in adapted and (line is None) != (edge.get("status") == "adapted-out"):
            errors.append(f"{src}:{edge.get('source_line')}: {edge['reference']}: "
                          f"destination_line {line} with status {edge.get('status')}")
        index.setdefault((src, line, edge["reference"]), []).append(edge)
    for src, line, ref in sorted(dependencies(package)):
        tag = f"{src}:{line}: {ref}"
        rows = index.get((src, line, ref), [])
        if len(rows) != 1:
            errors.append(f"{tag}: edge count {len(rows)}")
            continue
        edge = rows[0]
        kind = edge["kind"]
        if kind == "packaged-resource":
            file = inside(package, edge.get("destination_path", ""))
            if file is None or not file.is_file() or file.name != Path(ref).name:
                errors.append(f"{tag}: missing/escaping script")
        elif kind == "external-capability":
            gate = inside(package, edge.get("gate_entry_point", ""))
            if not all(edge.get(k, "").strip() for k in ("capability", "failure_rule")):
                errors.append(f"{tag}: missing capability/failure")
            if gate is None or not gate.is_file() or gate.name != "SKILL.md":
                errors.append(f"{tag}: missing/escaping gate")
            else:
                data = gate.read_bytes()
                if not data[data.index(b"\n---\n", 4) + 5:].startswith(portable_header(gate.parent.name).encode()):
                    errors.append(f"{tag}: bad gate")
            if src in adapted and not marked(package, src, line):
                errors.append(f"{tag}: no matching section marker")
        else:
            errors.append(f"{tag}: script classified {kind}")
        if not edge.get("failure_rule", "").strip() and kind == "packaged-resource":
            errors.append(f"{tag}: missing failure rule")
    return errors


# Test fixtures for adapted skills (section 3 header, section markers, destination lines).
HEADER_REF = "../../scripts/autopilot.py"
EXTERNAL = "${CLAUDE_PLUGIN_ROOT}/skills/e/scripts/x.py"
STEPS = "\n## Steps\n\n> Requires: `work.queue` (controller-required).\n\n"


def adapted_package(tmp: Path, body: str) -> tuple[Path, list[str]]:
    pkg = tmp / "plugins/p"
    for folder in ("skills/e", "scripts", "contracts"):
        (pkg / folder).mkdir(parents=True)
    (pkg / "scripts/autopilot.py").write_text("")
    (pkg / "contracts/capabilities.json").write_bytes(
        (ROOT / "plugins/autopilot/contracts/capabilities.json").read_bytes())
    skill = pkg / "skills/e/SKILL.md"
    skill.write_text("---\nname: e\n---\n" + portable_header("e") + body)
    return pkg, skill.read_text().splitlines()


def line_of(lines: list[str], text: str) -> int:
    return next(n for n, line in enumerate(lines, 1) if text in line)


def header_edge(lines: list[str]) -> dict:
    return {"source_path": "skills/e/SKILL.md", "source_line": None,
            "destination_line": line_of(lines, HEADER_REF), "reference": HEADER_REF,
            "kind": "packaged-resource", "status": "resolved",
            "destination_path": "plugins/p/scripts/autopilot.py", "failure_rule": "stop"}


def external_edge(lines: list[str]) -> dict:
    return {"source_path": "skills/e/SKILL.md", "source_line": 4,
            "destination_line": line_of(lines, f"python3 {EXTERNAL}"), "reference": EXTERNAL,
            "kind": "external-capability", "capability": "test", "failure_rule": "stop",
            "gate_entry_point": "plugins/p/skills/e/SKILL.md"}


class ResourceClosureTest(unittest.TestCase):
    def test_whole_tree_closure(self) -> None:
        edges = json.loads((ROOT / "tools/autopilot/source-map.json").read_text())["resource_edges"]
        errors = closure_errors(ROOT / "plugins/autopilot", edges)
        self.assertFalse(errors, f"{len(errors)} defects: {errors[:12]}")

    def test_named_and_discovered_helpers(self) -> None:
        names = {Path(ref).name for _, _, ref in dependencies(ROOT / "plugins/autopilot")}
        self.assertTrue((NAMED | {"record_item.py"}).issubset(names))

    def test_dependency_mutations(self) -> None:
        eq, yes = self.assertEqual, self.assertTrue
        with tempfile.TemporaryDirectory() as tmp:
            pkg, lines = adapted_package(Path(tmp), STEPS + f"python3 {EXTERNAL}\n")
            skill = pkg / "skills/e/SKILL.md"
            prefix = skill.read_bytes()[:-len(f"python3 {EXTERNAL}\n".encode())]
            header, edge = header_edge(lines), external_edge(lines)
            eq(closure_errors(pkg, [header, edge]), [])
            yes(closure_errors(pkg, [header]))
            for field, value in (("kind", "informational-provenance"),
                                 ("gate_entry_point", "plugins/p/../../outside/SKILL.md"),
                                 ("capability", ""), ("failure_rule", ""),
                                 ("kind", "packaged-resource")):
                with self.subTest(field=field):
                    yes(closure_errors(pkg, [header, edge | {field: value}]))
            for name in sorted(NAMED | {"record_item.py"}):
                with self.subTest(helper=name):
                    skill.write_bytes(prefix + f"python3 scripts/{name}\n".encode())
                    eq({r for _, _, r in dependencies(pkg)}, {HEADER_REF, f"scripts/{name}"})
                    yes(closure_errors(pkg, [header]))
            skill.write_bytes(prefix + b"python3 scripts/z.py\n")
            yes(closure_errors(pkg, [header, edge]))
            (pkg / "README.md").write_text(
                "scripts/x.py\nComparison: x.py.\nHistory: x.py.\n"
                "python3 x.py\nRun `x.py`\n`x.py <x>`\npython3 z.py\n"
                "does not use x.py.\nscripts/x.py\n"
                "```markdown\npython3 x.py\n```\n"
                "## A worked card\n\n```markdown\npython3 x.py\n```\n"
                "python3 x.py\nA helper `scripts/c.py`\nthis path does not use.\n")
            eq({n for src, n, _ in dependencies(pkg) if src == "README.md"},
               {1, 4, 5, 6, 7, 9, 11, 18})
            asset = pkg / "runtime.json"
            asset.write_text('{"source_path":"scripts/p.py","command":"python3 scripts/r.py"}')
            eq({r for src, _, r in dependencies(pkg) if src == asset.name},
               {"scripts/r.py"})
            yes(any(asset.name in e for e in closure_errors(pkg, [])))


# --- closure rules for adapted files -------------------------------------------------------

def test_adapted_file_edges_match_by_destination_line(tmp_path: Path) -> None:
    pkg, lines = adapted_package(tmp_path, STEPS + f"python3 {EXTERNAL}\n")
    header, edge = header_edge(lines), external_edge(lines)
    line = edge["destination_line"]
    assert line != edge["source_line"] and header["destination_line"] != line
    assert closure_errors(pkg, [header, edge]) == []
    by_source_line = {key: value for key, value in edge.items() if key != "destination_line"} | {"source_line": line}
    for broken in ([header, edge | {"destination_line": line - 1}], [header, by_source_line],
                   [edge], [header, edge, edge]):
        assert closure_errors(pkg, broken), broken


def test_reference_file_of_an_adapted_skill_matches_by_destination_line(tmp_path: Path) -> None:
    pkg, lines = adapted_package(tmp_path, "")
    reference = pkg / "skills/e/references/r.md"
    reference.parent.mkdir()
    reference.write_text("# R\n\nIntro.\n\nRun `python3 ../../scripts/autopilot.py --diagnose`.\n")
    edge = {"source_path": "skills/e/references/r.md", "source_line": 2, "destination_line": 5,
            "reference": HEADER_REF, "kind": "packaged-resource", "status": "resolved",
            "destination_path": "plugins/p/scripts/autopilot.py", "failure_rule": "stop"}
    assert closure_errors(pkg, [header_edge(lines), edge]) == []
    by_source_line = {key: value for key, value in edge.items() if key != "destination_line"} | {"source_line": 5}
    assert closure_errors(pkg, [header_edge(lines), by_source_line])


def test_unadapted_file_edges_keep_source_line_but_an_old_gate_is_a_bad_gate(tmp_path: Path) -> None:
    # No packaged skill keeps the old gate (task 17), so the gate bytes come from a commit before the adaptation.
    gated = "d2070148ef3f7260ca19591d66518909f4c503aa:plugins/autopilot/skills/use-sonnet/SKILL.md"
    data = subprocess.run(["git", "-C", str(ROOT), "show", gated], capture_output=True, check=True, timeout=60).stdout
    end = data.index(b"\n---\n", 4) + 5
    assert hashlib.sha256(data[end:end + GATE_SIZE]).hexdigest() == GATE_SHA
    pkg = tmp_path / "plugins/p"
    skill = pkg / "skills/e/SKILL.md"
    skill.parent.mkdir(parents=True)
    skill.write_bytes(b"---\nname: e\n---\n" + data[end:end + GATE_SIZE] + f"python3 {EXTERNAL}\n".encode())
    edge = {"source_path": "skills/e/SKILL.md", "source_line": 4, "reference": EXTERNAL,
            "kind": "external-capability", "capability": "test", "failure_rule": "stop",
            "gate_entry_point": "plugins/p/skills/e/SKILL.md"}
    # The edge still matches by its gate-stripped source line, but the old gate no longer passes as a gate.
    assert closure_errors(pkg, [edge]) == [f"skills/e/SKILL.md:4: {EXTERNAL}: bad gate"]
    raw_line = skill.read_text().splitlines().index(f"python3 {EXTERNAL}") + 1
    assert raw_line != 4
    assert f"skills/e/SKILL.md:4: {EXTERNAL}: edge count 0" in closure_errors(pkg, [edge | {"source_line": raw_line}])


def test_null_destination_line_needs_adapted_out_status(tmp_path: Path) -> None:
    pkg, lines = adapted_package(tmp_path / "gone", STEPS + "Nothing runs here.\n")
    gone = {"source_path": "skills/e/SKILL.md", "source_line": 4, "destination_line": None,
            "reference": EXTERNAL, "kind": "external-capability", "capability": "test",
            "failure_rule": "stop", "gate_entry_point": "plugins/p/skills/e/SKILL.md",
            "status": "adapted-out"}
    assert closure_errors(pkg, [header_edge(lines), gone]) == []
    for status in ("resolved", "adapted", None):
        assert closure_errors(pkg, [header_edge(lines), gone | {"status": status}]), status
    kept, kept_lines = adapted_package(tmp_path / "kept", STEPS + f"python3 {EXTERNAL}\n")
    assert closure_errors(kept, [header_edge(kept_lines), gone])
    held = external_edge(kept_lines)
    assert closure_errors(kept, [header_edge(kept_lines), held]) == []
    assert closure_errors(kept, [header_edge(kept_lines), held | {"status": "adapted-out"}])


@pytest.mark.parametrize("section, passes", [
    ("## Steps\n\n> Requires: `work.queue` (controller-required).\n", True),
    ("## Steps\n\n> Policy reference: `run-autopilot.loop` (ovcaq-required); not executable here.\n", True),
    ("## Steps\n\n> Requires: `use-sonnet.run` (unavailable).\n", True),
    ("## Steps\n\nPlain prose first.\n", False),
    ("## Steps\n\n> Requires: `work.queues` (controller-required).\n", False),
    ("## Steps\n\n> Requires: `work.queue` (ovcaq-required).\n", False),
    ("## Steps\n\n> Requires: `work.task` (local).\n", False),
    ("## Queue\n\n> Requires: `work.queue` (controller-required).\n\nText.\n\n## Steps\n", False),
    ("## Steps\n\n> Policy reference: `run-autopilot.loops` (ovcaq-required); not executable here.\n", False),
    ("## Steps\n\n> Policy reference: `run-autopilot.loop` (controller-required); not executable here.\n", False),
    ("## Steps\n\n> Policy reference: `work.task` (local); not executable here.\n", False),
], ids=["requires", "policy-reference", "unavailable", "no-marker", "unknown-id",
        "wrong-availability", "local-id", "sibling-section", "policy-unknown-id",
        "policy-wrong-availability", "policy-local-id"])
def test_external_capability_needs_a_matching_section_marker(tmp_path: Path, section: str, passes: bool) -> None:
    pkg, lines = adapted_package(tmp_path, f"\n{section}\npython3 {EXTERNAL}\n")
    errors = closure_errors(pkg, [header_edge(lines), external_edge(lines)])
    assert (errors == []) is passes, errors


def test_gate_entry_point_must_start_with_the_portable_header(tmp_path: Path) -> None:
    pkg, lines = adapted_package(tmp_path, STEPS + f"python3 {EXTERNAL}\n")
    edges = [header_edge(lines), external_edge(lines)]
    assert closure_errors(pkg, edges) == []
    skill = pkg / "skills/e/SKILL.md"
    good, front = skill.read_text(), "---\nname: e\n---\n"
    bullet = "- `ovcaq-required`: print the command's `refusal` string and stop.\n"
    cases = {"shifted-body": (good.replace(STEPS, "\nMore text.\n" + STEPS), True),
             "one-byte": (good.replace("three bases", "three basis"), False),
             "other-skill": (good.replace("(skill `e`)", "(skill `f`)"), False),
             "header-below-text": (good.replace(front, front + "Intro text first.\n\n"), False),
             "bullet-dropped": (good.replace(bullet, ""), False)}
    for case, (text, passes) in cases.items():
        assert text != good, case
        skill.write_text(text)
        moved = text.splitlines()
        errors = closure_errors(pkg, [header_edge(moved), external_edge(moved)])
        assert (errors == []) is passes, (case, errors)


# --- map_slice.py relines -------------------------------------------------------------------

encode = runpy.run_path(str(ROOT / "tools/autopilot/map_slice.py"))["encode"]


def map_document(edges: list[dict]) -> dict:
    return {"schema_version": 1, "assets": [], "behaviors": [], "regression_cases": [], "resource_edges": edges}


def placed(edge: dict, line: int | None) -> dict:
    return edge | {"destination_line": line} | ({"status": "adapted-out"} if line is None else {})


def relines_fixture(tmp: Path, body: str, edges: list[dict]) -> tuple[Path, Path, list[str]]:
    # The package path shares nothing with the map path, so relines must use --package-root.
    pkg = tmp / "elsewhere/pkg"
    for skill, text in (("e", body), ("e2", body)):
        (pkg / "skills" / skill).mkdir(parents=True)
        (pkg / "skills" / skill / "SKILL.md").write_text(f"---\nname: {skill}\n---\n" + portable_header(skill) + text)
    mapping = tmp / "maps/map.json"
    mapping.parent.mkdir(parents=True)
    mapping.write_bytes(encode(map_document(edges)))
    return pkg, mapping, (pkg / "skills/e/SKILL.md").read_text().splitlines()


def run_relines(pkg: Path, mapping: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / "tools/autopilot/map_slice.py"), "--map", str(mapping),
                           "relines", "--skill", "e", "--package-root", str(pkg), *extra],
                          capture_output=True, text=True, timeout=60)


def edge_at(source_line: int, reference: str, skill: str = "e") -> dict:
    return {"source_path": f"skills/{skill}/SKILL.md", "source_line": source_line,
            "reference": reference, "kind": "packaged-resource", "status": "resolved"}


def holding(lines: list[str], reference: str) -> list[int]:
    return [number for number, line in enumerate(lines, 1) if reference in line]


EQUAL_BODY = ("\n## Steps\n\nRun `python3 scripts/x.py --first`.\n\nThen `python3 scripts/xy.py`.\n\n"
              "Again `python3 scripts/x.py --second`.\n\nAlso `python3 scripts/y.py`.\n")
EQUAL_EDGES = [edge_at(30, "scripts/x.py"), edge_at(20, "scripts/y.py"), edge_at(10, "scripts/x.py"),
               edge_at(25, "scripts/xy.py"), edge_at(10, "scripts/x.py", "e2"),
               {"source_behavior_id": "P01", "reference": "tool", "kind": "external-capability"}]
DUPLICATE_BODY = "\n## Steps\n\nRun `python3 scripts/x.py`.\n\nAlso `python3 scripts/solo.py`.\n"
DUPLICATE_EDGES = [edge_at(583, "scripts/x.py"), edge_at(417, "scripts/x.py"), edge_at(236, "scripts/solo.py")]


def test_relines_maps_equal_counts_kth_to_kth_and_writes_only_with_write(tmp_path: Path) -> None:
    pkg, mapping, lines = relines_fixture(tmp_path, EQUAL_BODY, EQUAL_EDGES)
    first_x, second_x = holding(lines, "scripts/x.py")
    (xy,), (y,) = holding(lines, "scripts/xy.py"), holding(lines, "scripts/y.py")
    before = mapping.read_bytes()
    preview = run_relines(pkg, mapping)
    assert preview.returncode == 0, preview.stderr
    assert mapping.read_bytes() == before
    written = run_relines(pkg, mapping, "--write")
    assert written.returncode == 0, written.stderr
    expected = [placed(EQUAL_EDGES[0], second_x), placed(EQUAL_EDGES[1], y),
                placed(EQUAL_EDGES[2], first_x), placed(EQUAL_EDGES[3], xy), *EQUAL_EDGES[4:]]
    assert mapping.read_bytes() == encode(map_document(expected))


def test_relines_refuses_to_place_a_line_on_an_adapted_out_edge(tmp_path: Path) -> None:
    held = edge_at(10, "scripts/x.py") | {"destination_line": None, "status": "adapted-out"}
    pkg, mapping, _ = relines_fixture(tmp_path, "\n## Steps\n\nRun `python3 scripts/x.py`.\n", [held])
    before = mapping.read_bytes()
    for extra in ((), ("--write",)):
        result = run_relines(pkg, mapping, *extra)
        assert result.returncode == 2, (extra, result.stdout, result.stderr)
        assert "adapted-out" in result.stderr and "scripts/x.py" in result.stderr, result.stderr
        assert mapping.read_bytes() == before, extra


def test_relines_still_keeps_an_adapted_out_edge_dropped_with_an_explicit_null(tmp_path: Path) -> None:
    held = edge_at(10, "scripts/x.py") | {"destination_line": None, "status": "adapted-out"}
    pkg, mapping, _ = relines_fixture(tmp_path, "\n## Steps\n\nNo script here.\n", [held])
    result = run_relines(pkg, mapping, "--map", "10=null", "--write")
    assert result.returncode == 0, result.stderr
    assert mapping.read_bytes() == encode(map_document([placed(held, None)]))


def test_relines_for_a_skill_without_edges_changes_nothing(tmp_path: Path) -> None:
    pkg, mapping, _ = relines_fixture(tmp_path, EQUAL_BODY, [edge_at(10, "scripts/x.py", "e2")])
    before = mapping.read_bytes()
    result = run_relines(pkg, mapping, "--write")
    assert result.returncode == 0, result.stderr
    assert mapping.read_bytes() == before


def test_relines_rejects_ambiguous_duplicates(tmp_path: Path) -> None:
    pkg, mapping, lines = relines_fixture(tmp_path / "ambiguous", DUPLICATE_BODY, DUPLICATE_EDGES)
    (x_line,), (solo_line,) = holding(lines, "scripts/x.py"), holding(lines, "scripts/solo.py")
    before = mapping.read_bytes()
    for extra in ((), ("--write",), ("--map", "417=null", "--write")):
        result = run_relines(pkg, mapping, *extra)
        output = (result.stdout + result.stderr).replace(str(tmp_path.resolve()), "").replace(str(tmp_path), "")
        assert result.returncode == 2, (extra, output)
        assert mapping.read_bytes() == before, extra
        if not extra:
            assert re.search(r"\b417\b", output) and re.search(r"\b583\b", output), output
            assert "scripts/x.py" in output and "solo.py" not in output, output
    for case, (first, second) in {"first-dropped": (None, x_line), "second-dropped": (x_line, None)}.items():
        pkg, mapping, _ = relines_fixture(tmp_path / case, DUPLICATE_BODY, DUPLICATE_EDGES)
        values = [("null" if value is None else str(value)) for value in (first, second)]
        result = run_relines(pkg, mapping, "--map", f"417={values[0]}", "--map", f"583={values[1]}", "--write")
        assert result.returncode == 0, (case, result.stderr)
        # A null destination_line also sets status "adapted-out"; non-null edges keep their status.
        assert mapping.read_bytes() == encode(map_document([
            placed(DUPLICATE_EDGES[0], second), placed(DUPLICATE_EDGES[1], first),
            placed(DUPLICATE_EDGES[2], solo_line)])), case


@pytest.mark.parametrize("body, edges, entries, bad", [
    (DUPLICATE_BODY, DUPLICATE_EDGES, ("417=null", "583=LINE:scripts/solo.py"), "583"),
    (DUPLICATE_BODY, DUPLICATE_EDGES, ("417=null", "583=999"), "583"),
    (DUPLICATE_BODY, DUPLICATE_EDGES, ("417=null", "583=LINE:scripts/x.py"), None),
    (DUPLICATE_BODY, DUPLICATE_EDGES, ("417=null", "583=null"), "417|583"),
    (DUPLICATE_BODY, DUPLICATE_EDGES, ("417=LINE:scripts/x.py", "583=LINE:scripts/x.py"), "417|583"),
    (DUPLICATE_BODY, DUPLICATE_EDGES, ("417=null", "583=LINE:scripts/x.py", "999=LINE:scripts/solo.py"), "999"),
    (EQUAL_BODY, EQUAL_EDGES, ("10=null",), "10"),
    (EQUAL_BODY, EQUAL_EDGES, ("10=LINE:scripts/y.py",), "10"),
    (EQUAL_BODY, EQUAL_EDGES, ("10=LINE:scripts/x.py",), None),
    (EQUAL_BODY, EQUAL_EDGES, ("10=LINE:scripts/x.py", "10=LINE:scripts/x.py"), "10"),
], ids=["line-without-reference", "line-past-end", "valid-duplicate-map", "more-nulls-than-drop",
        "same-destination-twice", "unknown-source-line", "null-without-dropped-count",
        "other-reference-line", "valid-equal-map", "repeated-source-key"])
def test_relines_validates_map_entries(tmp_path: Path, body: str, edges: list[dict],
                                       entries: tuple[str, ...], bad: str | None) -> None:
    pkg, mapping, lines = relines_fixture(tmp_path, body, edges)
    arguments = []
    for entry in entries:
        source, _, target = entry.partition("=")
        if target.startswith("LINE:"):
            target = str(holding(lines, target[len("LINE:"):])[0])
        arguments += ["--map", f"{source}={target}"]
    before = mapping.read_bytes()
    result = run_relines(pkg, mapping, *arguments, "--write")
    if bad is None:
        assert result.returncode == 0, (entries, result.stdout, result.stderr)
        assert mapping.read_bytes() != before
        return
    stderr = result.stderr.replace(str(tmp_path.resolve()), "").replace(str(tmp_path), "")
    assert result.returncode == 2, (entries, result.stdout, result.stderr)
    assert "Traceback" not in result.stderr and re.search(rf"\b(?:{bad})\b", stderr), stderr
    assert mapping.read_bytes() == before


if __name__ == "__main__":
    unittest.main()

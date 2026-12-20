"""Every source behavior, regression and asset has an owner and a capability."""

from __future__ import annotations

import copy
import fnmatch
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[2]
MAP_PATH = ROOT / "tools/autopilot/source-map.json"
INVENTORY_PATH = ROOT / "tools/autopilot/source-inventory.json"
OWNER_CLASSES_PATH = ROOT / "tools/autopilot/owner-classes.json"
CAPABILITIES_PATH = ROOT / "plugins/autopilot/contracts/capabilities.json"

OWNED_BEHAVIOR_COUNT = 417
OWNED_REGRESSION_COUNT = 431

OWNER_CLASSES = {"local", "controller-dependent", "advanced-runtime"}
AVAILABILITIES = {"local", "controller-required", "ovcaq-required", "unavailable"}
CLASS_FOR_AVAILABILITY = {
    "local": "local",
    "controller-required": "controller-dependent",
    "ovcaq-required": "advanced-runtime",
    "unavailable": "local",
}
SKILLS = {
    "design-solution", "fast-track", "plan-tasks", "review-blindly", "review-plan",
    "review-work-completion", "run-autopilot", "use-codex", "use-gemini", "use-sonnet", "work",
}
MUTATION_TARGETS = {"workflow_state", "task_queue", "attempts", "prd_lifecycle", "records", "schedule"}
OPTIONAL_INTEGRATIONS = {
    "codex", "gemini", "sonnet-runner", "qwen", "engram", "catchup", "consensus-workflow", "notification",
}
REQUIRED_COMMAND_KEYS = {"id", "skill", "availability", "inputs", "writes", "mutates", "integrations", "fallback", "refusal"}
STATE_PATH = PurePosixPath("docs/dev/project-management/autopilot/state.json")
FORBIDDEN_WRITE_PROBES = (STATE_PATH.as_posix(), "docs/dev/project-management/prds/wip/x.md")
COMMAND_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\.[a-z0-9]+(?:-[a-z0-9]+)*")
SKILL_PROCEDURE = re.compile(r"plugins/autopilot/skills/([^/]+)/")
NATIVE_FALLBACK = "native-agent-same-model"

COMMAND_TABLE = {
    "design-solution.design": ("local", set()),
    "design-solution.design-rework": ("local", set()),
    "plan-tasks.plan": ("local", set()),
    "plan-tasks.persist-tasks": ("controller-required", {"task_queue", "workflow_state"}),
    "plan-tasks.replan": ("controller-required", {"task_queue", "workflow_state"}),
    "review-plan.review": ("local", set()),
    "work.task": ("local", set()),
    "work.queue": ("controller-required", {"task_queue", "attempts", "workflow_state"}),
    "work.handoff": ("controller-required", {"workflow_state"}),
    "review-work-completion.review": ("local", set()),
    "review-work-completion.certify": ("controller-required", {"records", "workflow_state", "prd_lifecycle"}),
    "review-blindly.review": ("local", set()),
    "fast-track.card": ("local", set()),
    "fast-track.record": ("controller-required", {"records", "attempts"}),
    "run-autopilot.run": ("controller-required", {"workflow_state", "prd_lifecycle", "task_queue"}),
    "run-autopilot.status": ("controller-required", set()),
    "run-autopilot.review-batch": ("controller-required", {"records"}),
    "run-autopilot.loop": ("ovcaq-required", {"schedule"}),
    "run-autopilot.wave": ("ovcaq-required", {"schedule"}),
    "use-codex.run": ("local", set()),
    "use-codex.hook-doctor": ("local", set()),
    "use-sonnet.run": ("unavailable", set()),
    "use-gemini.run": ("unavailable", set()),
}


@lru_cache(maxsize=None)
def _load(path: Path) -> dict:
    return json.loads(path.read_bytes())


def load(path: Path) -> dict:
    """Return a private copy, so no test can leak a mutation into another."""
    return copy.deepcopy(_load(path))


def _id_set_mismatch(actual: list[str], expected: list[str]) -> list[str]:
    have, want = Counter(actual), Counter(expected)
    return sorted(item for item in set(have) | set(want) if have[item] != 1 or want[item] != 1)


def _repo_name(row: dict) -> str:
    return row["owner_repository"].split("/", 1)[1]


def reconcile(mapping: dict, inventory: dict) -> list[str]:
    """Return the id of every row that disagrees with the independent inventory."""
    expected = inventory["expected_behavior_ids"]
    partition = [
        *inventory["principal_inventory_ids"], *inventory["expanded_inventory_ids"],
        *inventory["configuration_field_ids"], *inventory["code_only_ids"],
    ]
    problems = _id_set_mismatch(partition, expected)
    problems += _id_set_mismatch([row["source_behavior_id"] for row in mapping["behaviors"]], expected)
    problems += _id_set_mismatch(
        [row["source_regression_id"] for row in mapping["regression_cases"]], inventory["source_regression_ids"])
    problems += _id_set_mismatch(
        [row["source_asset_id"] for row in mapping["assets"] if row.get("source_asset_id") is not None],
        inventory["required_asset_ids"])
    for row in mapping["behaviors"]:
        case_id = f"{_repo_name(row)}-{row['delivery_prd']}-{row['source_behavior_id']}"
        if [case.get("case_id") for case in row.get("acceptance_cases", [])].count(case_id) != 1:
            problems.append(row["source_behavior_id"])
    sources = {row["source_regression_id"]: row for row in inventory["regression_cases"]}
    for row in mapping["regression_cases"]:
        source = sources.get(row["source_regression_id"])
        if source is None:
            continue
        scenario = (f"{_repo_name(row)}-{row['delivery_prd']}-regression-"
                    f"{source['source_path']}::{source['test_identity']}")
        if row.get("equivalent_target_scenario") != scenario:
            problems.append(row["source_regression_id"])
    return problems


def derived_class(row: dict) -> str | None:
    """Owner class of a row that 00015 does not own, from its owner pair alone."""
    if row["owner_repository"] in ("buvis/ovcaq", "buvis/lantern"):
        return "advanced-runtime"
    if row["owner_repository"] != "buvis/agent-plugins":
        return None
    # 00111, 00114 and 00116 are the split PRDs of PRD 00020 that own map rows.
    if row["delivery_prd"] in ("00016", "00018", "00019", "00020", "00021", "00111", "00114", "00116"):
        return "controller-dependent"
    if row["delivery_prd"] in ("00002", "00012", "00013", "00014"):
        return "local"
    return None


def _is_schema_one(value: object) -> bool:
    return type(value) is int and value == 1


def _procedure_skill(row: dict) -> str | None:
    """Skill directory named by a row's destination_procedure, or None when it names no skill."""
    procedure = row.get("destination_procedure")
    match = SKILL_PROCEDURE.match(procedure) if isinstance(procedure, str) else None
    return match.group(1) if match else None


def _entry_matches(entry: object, commands: dict, skill: str | None) -> bool:
    if not isinstance(entry, dict) or set(entry) != {"class", "command"}:
        return False
    command = commands.get(entry["command"]) if isinstance(entry["command"], str) else None
    if entry["class"] not in OWNER_CLASSES or command is None:
        return False
    if skill is not None and command.get("skill") != skill:
        return False
    return CLASS_FOR_AVAILABILITY.get(command.get("availability")) == entry["class"]


def coverage_problems(mapping: dict, owner_classes: dict, capabilities: dict) -> list[str]:
    """Return the id of every unowned row, extra key, mismatched class or skill, or local mutating command."""
    commands = {command["id"]: command for command in capabilities["commands"]}
    problems = [] if _is_schema_one(owner_classes.get("schema_version")) else ["schema_version"]
    problems += [command["id"] for command in capabilities["commands"]
                 if command.get("mutates") and command.get("availability") == "local"]
    sections = (("behaviors", "source_behavior_id", "behaviors"),
                ("regressions", "source_regression_id", "regression_cases"))
    for section, key, rows in sections:
        owned = owner_classes.get(section, {})
        mine = set()
        for row in mapping[rows]:
            if row["delivery_prd"] != "00015":
                if derived_class(row) is None:
                    problems.append(row[key])
                continue
            mine.add(row[key])
            if not _entry_matches(owned.get(row[key]), commands, _procedure_skill(row)):
                problems.append(row[key])
        problems += sorted(set(owned) - mine)
    return problems


def _is_str_list(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _is_unique_str_list(value: object) -> bool:
    return _is_str_list(value) and len(set(value)) == len(value)


def _write_allowed(pattern: str) -> bool:
    """Reject a pattern that could match state.json or a path under prds/, case-insensitively."""
    path = PurePosixPath(pattern.casefold())
    if path.is_absolute() or ".." in path.parts or "prds" in path.parts:
        return False
    return not any(fnmatch.fnmatchcase(probe, path.as_posix()) for probe in FORBIDDEN_WRITE_PROBES)


def _refusal_matches(availability: str, refusal: object) -> bool:
    if availability == "local":
        return refusal is None
    prefix = f"{availability}: "
    return isinstance(refusal, str) and refusal.startswith(prefix) and refusal[len(prefix):].strip() != ""


def _fallback_matches(availability: str, fallback: object) -> bool:
    if availability == "unavailable":
        return fallback is None or (isinstance(fallback, str) and fallback != "")
    return fallback is None


def _command_follows_rules(command: dict) -> bool:
    if command.keys() != REQUIRED_COMMAND_KEYS or command["availability"] not in AVAILABILITIES:
        return False
    availability, command_id, skill = command["availability"], command["id"], command["skill"]
    return all((
        isinstance(command_id, str) and COMMAND_ID.fullmatch(command_id) is not None,
        isinstance(command_id, str) and command_id.split(".")[0] == skill,
        skill in SKILLS,
        _is_str_list(command["inputs"]),
        _is_unique_str_list(command["mutates"]) and set(command["mutates"]) <= MUTATION_TARGETS,
        not (availability in ("local", "unavailable") and command["mutates"]),
        _is_unique_str_list(command["writes"]) and all(_write_allowed(pattern) for pattern in command["writes"]),
        _is_unique_str_list(command["integrations"]) and set(command["integrations"]) <= OPTIONAL_INTEGRATIONS,
        _refusal_matches(availability, command["refusal"]),
        _fallback_matches(availability, command["fallback"]),
    ))


def capability_problems(capabilities: dict) -> list[str]:
    """Return the id of every command that breaks a capabilities.json field rule."""
    problems = [] if _is_schema_one(capabilities.get("schema_version")) else ["schema_version"]
    ids = Counter(command.get("id") for command in capabilities["commands"])
    for command in capabilities["commands"]:
        if ids[command.get("id")] != 1 or not _command_follows_rules(command):
            problems.append(command.get("id"))
    return list(dict.fromkeys(problems))


def _find(rows: list[dict], key: str, value: str) -> dict:
    return next(row for row in rows if row[key] == value)


def _command(capabilities: dict, command_id: str) -> dict:
    return _find(capabilities["commands"], "id", command_id)


# --- reconciliation ---------------------------------------------------------


def test_inventory_reconciles_with_source() -> None:
    mapping, inventory = load(MAP_PATH), load(INVENTORY_PATH)
    assert inventory["configuration_field_ids"], "configuration fields are behavior rows and must be inventoried"
    assert set(inventory["configuration_field_ids"]) <= set(inventory["expected_behavior_ids"])
    assert reconcile(mapping, inventory) == []


def test_reconciliation_of_empty_inventory_and_map_reports_nothing() -> None:
    empty_map = {"behaviors": [], "regression_cases": [], "assets": []}
    empty_inventory = {
        "expected_behavior_ids": [], "principal_inventory_ids": [], "expanded_inventory_ids": [],
        "configuration_field_ids": [], "code_only_ids": [], "source_regression_ids": [],
        "required_asset_ids": [], "regression_cases": [],
    }
    assert reconcile(empty_map, empty_inventory) == []
    inventory = load(INVENTORY_PATH)
    assert len(reconcile(empty_map, inventory)) > len(inventory["expected_behavior_ids"])


def _drop_behavior(mapping: dict, behavior_id: str) -> str:
    mapping["behaviors"].remove(_find(mapping["behaviors"], "source_behavior_id", behavior_id))
    return behavior_id


def _first_owned(rows: list[dict], key: str, prd: str) -> str:
    return next(row[key] for row in rows if row["delivery_prd"] == prd)


def _set_case_id(mapping: dict, behavior_id: str, case_id: str) -> str:
    _find(mapping["behaviors"], "source_behavior_id", behavior_id)["acceptance_cases"][0]["case_id"] = case_id
    return behavior_id


def _borrow_case_id(mapping: dict, inventory: dict) -> str:
    lender, borrower = inventory["configuration_field_ids"][:2]
    lent = _find(mapping["behaviors"], "source_behavior_id", lender)["acceptance_cases"][0]["case_id"]
    return _set_case_id(mapping, borrower, lent)


def _duplicate_case(mapping: dict, inventory: dict) -> str:
    row = _find(mapping["behaviors"], "source_behavior_id", inventory["principal_inventory_ids"][0])
    row["acceptance_cases"].append(copy.deepcopy(row["acceptance_cases"][0]))
    return row["source_behavior_id"]


def _drop_cases(mapping: dict, inventory: dict) -> str:
    row = _find(mapping["behaviors"], "source_behavior_id", inventory["code_only_ids"][-1])
    row["acceptance_cases"] = []
    return row["source_behavior_id"]


def _set_scenario(mapping: dict, regression_id: str, scenario: str) -> str:
    _find(mapping["regression_cases"], "source_regression_id", regression_id)["equivalent_target_scenario"] = scenario
    return regression_id


def _borrow_scenario(mapping: dict, inventory: dict) -> str:
    lender, borrower = mapping["regression_cases"][:2]
    return _set_scenario(mapping, borrower["source_regression_id"], lender["equivalent_target_scenario"])


def _strip_script_suffix(mapping: dict, inventory: dict) -> str:
    row = next(row for row in mapping["regression_cases"] if "::" not in row["source_regression_id"])
    return _set_scenario(mapping, row["source_regression_id"], row["equivalent_target_scenario"].rsplit("::", 1)[0])


def _add_script_suffix(mapping: dict, inventory: dict) -> str:
    row = next(row for row in mapping["regression_cases"] if "::" in row["source_regression_id"])
    return _set_scenario(mapping, row["source_regression_id"], row["equivalent_target_scenario"] + "::script-or-module")


def _drop_regression(mapping: dict, inventory: dict) -> str:
    return mapping["regression_cases"].pop(-1)["source_regression_id"]


def _drop_asset(mapping: dict, inventory: dict) -> str:
    row = next(row for row in mapping["assets"] if row.get("source_asset_id") is not None)
    mapping["assets"].remove(row)
    return row["source_asset_id"]


def _unlist_field(mapping: dict, inventory: dict) -> str:
    return inventory["configuration_field_ids"].pop(0)


MAP_MUTATIONS = {
    "drop-first-configuration-field-row": lambda m, i: _drop_behavior(m, i["configuration_field_ids"][0]),
    "drop-last-configuration-field-row": lambda m, i: _drop_behavior(m, i["configuration_field_ids"][-1]),
    "blank-00015-case-id": lambda m, i: _set_case_id(m, _first_owned(m["behaviors"], "source_behavior_id", "00015"), ""),
    "blank-ovcaq-case-id": lambda m, i: _set_case_id(m, _first_owned(m["behaviors"], "source_behavior_id", "00059"), ""),
    "borrow-another-rows-case-id": _borrow_case_id,
    "duplicate-acceptance-case": _duplicate_case,
    "drop-acceptance-cases": _drop_cases,
    "blank-regression-scenario": lambda m, i: _set_scenario(m, m["regression_cases"][0]["source_regression_id"], ""),
    "borrow-another-rows-scenario": _borrow_scenario,
    "strip-script-suffix": _strip_script_suffix,
    "add-script-suffix-to-test-row": _add_script_suffix,
    "drop-regression-row": _drop_regression,
    "drop-source-asset-row": _drop_asset,
    "unlist-configuration-field": _unlist_field,
}


@pytest.mark.parametrize("mutate", MAP_MUTATIONS.values(), ids=MAP_MUTATIONS.keys())
def test_dropped_field_or_acceptance_fails(mutate) -> None:
    mapping, inventory = load(MAP_PATH), load(INVENTORY_PATH)
    offender = mutate(mapping, inventory)
    assert offender
    assert reconcile(mapping, inventory) == [offender]
    assert reconcile(load(MAP_PATH), load(INVENTORY_PATH)) == []


# --- owner classes and coverage ---------------------------------------------


def test_source_behavior_coverage() -> None:
    mapping, owner_classes, capabilities = load(MAP_PATH), load(OWNER_CLASSES_PATH), load(CAPABILITIES_PATH)
    assert type(owner_classes["schema_version"]) is int and owner_classes["schema_version"] == 1
    assert len(owner_classes["behaviors"]) == OWNED_BEHAVIOR_COUNT
    assert len(owner_classes["regressions"]) == OWNED_REGRESSION_COUNT
    assert {entry["class"] for section in ("behaviors", "regressions")
            for entry in owner_classes[section].values()} <= OWNER_CLASSES
    assert coverage_problems(mapping, owner_classes, capabilities) == []


def _pop_first(owner: dict, caps: dict, section: str) -> list[str]:
    key = next(iter(owner[section]))
    del owner[section][key]
    return [key]


def _extra_key(owner: dict, caps: dict, mapping: dict) -> list[str]:
    owner["behaviors"]["P01-not-a-row"] = {"class": "local", "command": "work.task"}
    return ["P01-not-a-row"]


def _foreign_key(owner: dict, caps: dict, mapping: dict) -> list[str]:
    row_id = next(row["source_regression_id"] for row in mapping["regression_cases"] if row["delivery_prd"] != "00015")
    owner["regressions"][row_id] = {"class": "controller-dependent", "command": "work.queue"}
    return [row_id]


def _mismatched_class(owner: dict, caps: dict, mapping: dict) -> list[str]:
    key, entry = next(iter(owner["regressions"].items()))
    entry["command"] = next(command["id"] for command in caps["commands"]
                            if CLASS_FOR_AVAILABILITY[command["availability"]] != entry["class"])
    return [key]


def _set_entry(owner: dict, field: str, value: str) -> list[str]:
    key, entry = next(iter(owner["behaviors"].items()))
    entry[field] = value
    return [key]


def _local_mutates(owner: dict, caps: dict, mapping: dict) -> list[str]:
    _command(caps, "work.task")["mutates"] = ["task_queue"]
    return ["work.task"]


def _command_of_another_skill(owner: dict, caps: dict, mapping: dict) -> list[str]:
    row = next(row for row in mapping["behaviors"]
               if row["delivery_prd"] == "00015" and _procedure_skill(row) == "fast-track")
    entry = owner["behaviors"][row["source_behavior_id"]]
    availability = _command(caps, entry["command"])["availability"]
    entry["command"] = next(command["id"] for command in caps["commands"]
                            if command["availability"] == availability and command["skill"] != "fast-track")
    return [row["source_behavior_id"]]


COVERAGE_MUTATIONS = {
    "unowned-behavior": lambda o, c, m: _pop_first(o, c, "behaviors"),
    "unowned-regression": lambda o, c, m: _pop_first(o, c, "regressions"),
    "extra-key": _extra_key,
    "extra-key-of-a-row-00015-does-not-own": _foreign_key,
    "class-availability-mismatch": _mismatched_class,
    "availability-used-as-class": lambda o, c, m: _set_entry(o, "class", "controller-required"),
    "near-miss-command-id": lambda o, c, m: _set_entry(o, "command", "work.tasks"),
    "non-empty-mutates-local-command": _local_mutates,
    "command-outside-the-destination-skill": _command_of_another_skill,
}


@pytest.mark.parametrize("mutate", COVERAGE_MUTATIONS.values(), ids=COVERAGE_MUTATIONS.keys())
def test_coverage_reports_each_offender_by_id(mutate) -> None:
    mapping, owner_classes, capabilities = load(MAP_PATH), load(OWNER_CLASSES_PATH), load(CAPABILITIES_PATH)
    offenders = mutate(owner_classes, capabilities, mapping)
    assert coverage_problems(mapping, owner_classes, capabilities) == offenders


def _cmd(command_id: str, availability: str, mutates: list[str], fallback: str | None = None) -> dict:
    refusal = None if availability == "local" else f"{availability}: reason"
    return {"id": command_id, "skill": command_id.split(".")[0], "availability": availability, "inputs": [],
            "writes": [], "mutates": mutates, "integrations": [], "fallback": fallback, "refusal": refusal}


def _row(key: str, row_id: str, repository: str, prd: str) -> dict:
    return {key: row_id, "owner_repository": f"buvis/{repository}", "delivery_prd": prd}


def synthetic() -> tuple[dict, dict, dict]:
    behavior, regression = "source_behavior_id", "source_regression_id"
    mapping = {
        "behaviors": [{**_row(behavior, "BEH-1", "agent-plugins", "00015"),
                       "destination_procedure": "plugins/autopilot/skills/work/SKILL.md"},
                      _row(behavior, "BEH-2", "agent-plugins", "00015"),
                      {**_row(behavior, "BEH-5", "agent-plugins", "00015"),
                       "destination_procedure": "plugins/autopilot/README.md"},
                      _row(behavior, "BEH-3", "ovcaq", "00059"),
                      _row(behavior, "BEH-4", "agent-plugins", "00012")],
        "regression_cases": [_row(regression, "a.py::test_one", "agent-plugins", "00015"),
                             _row(regression, "a.py::test_two", "lantern", "00002"),
                             _row(regression, "b.sh", "agent-plugins", "00019")],
    }
    capabilities = {"schema_version": 1, "commands": [
        _cmd("work.task", "local", []), _cmd("work.queue", "controller-required", ["task_queue"]),
        _cmd("run-autopilot.loop", "ovcaq-required", ["schedule"]),
        _cmd("use-sonnet.run", "unavailable", [], NATIVE_FALLBACK)]}
    owner_classes = {"schema_version": 1,
                     "behaviors": {"BEH-1": {"class": "local", "command": "work.task"},
                                   "BEH-2": {"class": "controller-dependent", "command": "work.queue"},
                                   "BEH-5": {"class": "local", "command": "use-sonnet.run"}},
                     "regressions": {"a.py::test_one": {"class": "advanced-runtime", "command": "run-autopilot.loop"}}}
    return mapping, owner_classes, capabilities


def test_coverage_accepts_every_correspondence_and_empty_input() -> None:
    assert coverage_problems(*synthetic()) == []
    empty = {"behaviors": [], "regression_cases": []}
    assert coverage_problems(empty, {"schema_version": 1, "behaviors": {}, "regressions": {}},
                             {"schema_version": 1, "commands": []}) == []


@pytest.mark.parametrize(("repository", "prd", "owned"), [
    ("ovcaq", "00099", True), ("lantern", "00001", True), ("agent-plugins", "00021", True),
    ("agent-plugins", "00111", True), ("agent-plugins", "00114", True), ("agent-plugins", "00116", True),
    ("agent-plugins", "00002", True), ("agent-plugins", "00017", False), ("agent-plugins", "000120", False),
    ("ovcaq-archive", "00059", False), ("agent-plugins-x", "00012", False),
])
def test_rows_outside_00015_take_their_class_from_the_owner_pair(repository: str, prd: str, owned: bool) -> None:
    mapping, owner_classes, capabilities = synthetic()
    mapping["behaviors"][-1].update(owner_repository=f"buvis/{repository}", delivery_prd=prd)
    assert coverage_problems(mapping, owner_classes, capabilities) == ([] if owned else ["BEH-4"])


@pytest.mark.parametrize("prd", ["00020", "00111", "00114", "00116"])
def test_split_prds_of_00020_keep_its_controller_dependent_class(prd: str) -> None:
    assert derived_class({"owner_repository": "buvis/agent-plugins", "delivery_prd": prd}) == "controller-dependent"


def test_unavailable_commands_take_only_local_rows() -> None:
    mapping, owner_classes, capabilities = synthetic()
    owner_classes["behaviors"]["BEH-5"]["class"] = "controller-dependent"
    assert coverage_problems(mapping, owner_classes, capabilities) == ["BEH-5"]


def test_coverage_lists_every_offender_not_only_the_first() -> None:
    mapping, owner_classes, capabilities = synthetic()
    del owner_classes["behaviors"]["BEH-1"]
    owner_classes["regressions"]["a.py::test_one"]["class"] = "local"
    owner_classes["regressions"]["b.sh"] = {"class": "controller-dependent", "command": "work.queue"}
    _command(capabilities, "work.task")["mutates"] = ["records"]
    assert coverage_problems(mapping, owner_classes, capabilities) == ["work.task", "BEH-1", "a.py::test_one", "b.sh"]


def test_coverage_reads_the_capabilities_it_is_given() -> None:
    mapping, owner_classes, capabilities = synthetic()
    _command(capabilities, "work.queue")["availability"] = "ovcaq-required"
    assert coverage_problems(mapping, owner_classes, capabilities) == ["BEH-2"]
    owner_classes["schema_version"] = 2
    assert coverage_problems(mapping, owner_classes, synthetic()[2]) == ["schema_version"]


def test_owned_row_command_belongs_to_the_skill_its_destination_procedure_names() -> None:
    mapping, owner_classes, capabilities = synthetic()
    mapping["behaviors"][0]["destination_procedure"] = "plugins/autopilot/skills/review-plan/SKILL.md"
    assert coverage_problems(mapping, owner_classes, capabilities) == ["BEH-1"]
    capabilities["commands"].append(_cmd("review-plan.review", "local", []))
    owner_classes["behaviors"]["BEH-1"]["command"] = "review-plan.review"
    assert coverage_problems(mapping, owner_classes, capabilities) == []


@pytest.mark.parametrize("version", [True, 1.0, "1", 2, None])
def test_schema_version_must_be_the_integer_one(version: object) -> None:
    mapping, owner_classes, capabilities = synthetic()
    owner_classes["schema_version"] = version
    assert coverage_problems(mapping, owner_classes, capabilities) == ["schema_version"]
    assert capability_problems({"schema_version": version, "commands": []}) == ["schema_version"]


# --- capabilities.json field rules -----------------------------------------


def test_capabilities_list_exactly_the_contract_commands() -> None:
    capabilities = load(CAPABILITIES_PATH)
    assert type(capabilities["schema_version"]) is int and capabilities["schema_version"] == 1
    commands = capabilities["commands"]
    assert [command["id"] for command in commands].count("plan-tasks.plan") == 1
    assert {command["id"]: (command["availability"], set(command["mutates"])) for command in commands} == COMMAND_TABLE
    assert len(commands) == len(COMMAND_TABLE)
    assert {command["skill"] for command in commands} == SKILLS
    assert _command(capabilities, "use-sonnet.run")["fallback"] == NATIVE_FALLBACK
    assert _command(capabilities, "use-gemini.run")["fallback"] == NATIVE_FALLBACK


def test_capabilities_follow_every_field_rule() -> None:
    assert capability_problems(load(CAPABILITIES_PATH)) == []
    assert capability_problems({"schema_version": 1, "commands": []}) == []
    assert capability_problems({"schema_version": 2, "commands": []}) == ["schema_version"]


REJECTED = [
    ("plan-tasks.plan", "id", "plan-tasks.Plan", "plan-tasks.Plan"),
    ("plan-tasks.plan", "id", "plan-tasks", "plan-tasks"),
    ("plan-tasks.plan", "id", "plan-tasks.plan.extra", "plan-tasks.plan.extra"),
    ("plan-tasks.plan", "id", "plan-tasks.plan-", "plan-tasks.plan-"),
    ("plan-tasks.plan", "id", "review-plan.review", "review-plan.review"),
    ("plan-tasks.plan", "skill", "plan-task", "plan-tasks.plan"),
    ("plan-tasks.plan", "skill", "review-plan", "plan-tasks.plan"),
    ("work.queue", "availability", "controller", "work.queue"),
    ("work.queue", "mutates", ["workflow-state"], "work.queue"),
    ("work.task", "mutates", ["task_queue"], "work.task"),
    ("use-sonnet.run", "mutates", ["schedule"], "use-sonnet.run"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/autopilot/state.json"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["./docs/dev/project-management/autopilot/state.json"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/prds/wip/<prd-stem>.md"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["/tmp/plan.md"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["**"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/autopilot/*"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/*/wip/*.md"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/prds"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/autopilot/STATE.JSON"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/PRDS/wip/<prd-stem>.md"], "plan-tasks.plan"),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/plans/<prd-stem>-tasks.md"] * 2, "plan-tasks.plan"),
    ("work.queue", "mutates", ["task_queue", "task_queue", "attempts", "workflow_state"], "work.queue"),
    ("use-codex.run", "integrations", ["codex-cli"], "use-codex.run"),
    ("use-codex.run", "integrations", "codex", "use-codex.run"),
    ("use-codex.run", "integrations", ["codex", "codex"], "use-codex.run"),
    ("work.task", "also_mutates", ["task_queue"], "work.task"),
    ("work.queue", "refusal", "controller-required: ", "work.queue"),
    ("work.queue", "refusal", "controller-required:    ", "work.queue"),
    ("plan-tasks.plan", "refusal", "controller-required: needs the controller", "plan-tasks.plan"),
    ("work.queue", "refusal", None, "work.queue"),
    ("work.queue", "refusal", "ovcaq-required: needs ovcaq", "work.queue"),
    ("work.queue", "refusal", "controller-required:needs the controller", "work.queue"),
    ("run-autopilot.loop", "refusal", "controller-required: needs the controller", "run-autopilot.loop"),
    ("use-sonnet.run", "refusal", "unavailable:runner not shipped", "use-sonnet.run"),
    ("plan-tasks.plan", "fallback", "native-agent-same-model", "plan-tasks.plan"),
    ("use-sonnet.run", "fallback", "", "use-sonnet.run"),
    ("use-sonnet.run", "fallback", 5, "use-sonnet.run"),
]


@pytest.mark.parametrize(("command_id", "field", "value", "offender"), REJECTED,
                         ids=[f"{row[0]}-{row[1]}-{index}" for index, row in enumerate(REJECTED)])
def test_capability_field_rule_rejects_breaking_value(command_id: str, field: str, value: object, offender: str) -> None:
    capabilities = load(CAPABILITIES_PATH)
    _command(capabilities, command_id)[field] = value
    assert capability_problems(capabilities) == [offender]


@pytest.mark.parametrize("field", sorted(REQUIRED_COMMAND_KEYS - {"id"}))
def test_capability_without_a_contract_field_is_rejected(field: str) -> None:
    capabilities = load(CAPABILITIES_PATH)
    del _command(capabilities, "work.handoff")[field]
    assert capability_problems(capabilities) == ["work.handoff"]


ACCEPTED = [
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/plans/<prd-stem>-tasks.md"]),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/prds-index.md", "docs/dev/project-management/plans/prds.md"]),
    ("plan-tasks.plan", "writes", ["docs/dev/project-management/autopilot/state.json.lock"]),
    ("use-codex.run", "integrations", ["codex", "notification"]),
    ("use-codex.run", "integrations", []),
    ("work.queue", "refusal", "controller-required: needs the controller"),
    ("run-autopilot.loop", "refusal", "ovcaq-required: needs ovcaq"),
    ("use-sonnet.run", "refusal", "unavailable: runner not shipped"),
    ("use-sonnet.run", "fallback", None),
    ("use-gemini.run", "fallback", "work.task"),
    ("work.queue", "mutates", ["task_queue", "attempts", "workflow_state", "records"]),
]


@pytest.mark.parametrize(("command_id", "field", "value"), ACCEPTED,
                         ids=[f"{row[0]}-{row[1]}-{index}" for index, row in enumerate(ACCEPTED)])
def test_capability_field_rule_accepts_conforming_value(command_id: str, field: str, value: object) -> None:
    capabilities = load(CAPABILITIES_PATH)
    _command(capabilities, command_id)[field] = value
    assert capability_problems(capabilities) == []

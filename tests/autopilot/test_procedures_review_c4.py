"""AP00015 cycle-4 review: the review-work-completion text matches the packaged staging call (R1, R3, R4), the
generic-agent fallback keeps the staged prompt (R9), the uncertified run says where its dirty paths come from (R13),
and each Copilot review fix that shipped as text alone stays bound to that text (R6)."""

from __future__ import annotations

import importlib
import inspect
import re
import sys
from pathlib import Path

import pytest
import test_review_helpers as helpers
from procedure_checks import SKILLS

if str(helpers.SCRIPTS) not in sys.path:
    sys.path.insert(0, str(helpers.SCRIPTS))

reports = importlib.import_module("reports")
review_stage = importlib.import_module("review_stage")

stage = helpers.stage
root = helpers.root

RWC = SKILLS / "review-work-completion"


def flat(relative: str) -> str:
    """A skill file's text on one line, so a wrapped sentence still matches."""
    return " ".join((SKILLS / relative).read_text(encoding="utf-8").split())


SKILL = flat("review-work-completion/SKILL.md")


def documented_root(pattern: str) -> str:
    match = re.search(pattern, SKILL)
    assert match, pattern
    return match.group(1).replace("<prd-stem>", "00019-review").replace("<cycle>", "c1")


def test_the_documented_artifact_root_lets_blake_stage_into_his_documented_blind_root(stage, root):
    shared = root / documented_root(r"`artifact_root` \([^()`]*`(docs/dev/tmp[^`]*)`\)")
    blind = root / documented_root(r"`(docs/dev/tmp/[^`]*blind[^`]*)` to `reports\.stage_blind_inputs`")
    staged = helpers.call(stage, root, artifact_root=shared)
    assert staged["ok"] is True, staged
    result = reports.stage_blind_inputs(staged, blind)
    assert blind.resolve() in Path(result["prompt"]).resolve().parents


def test_the_documented_stage_request_names_schema_version_and_every_stage_review_field():
    sentence = re.search(r"The request's keyword fields are:(.*?)Write it to", SKILL)
    assert sentence
    named = set(re.findall(r"`([a-z_]+)`", sentence.group(1)))
    assert named == {"schema_version", *inspect.signature(review_stage.stage_review).parameters}


def test_the_exit_code_note_gives_each_refusal_the_exit_code_the_facade_returns():
    refusals = set(re.findall(r'_refusal\(\s*"([a-z-]+)"',
                              (helpers.SCRIPTS / "review_stage.py").read_text(encoding="utf-8")))
    facade = (helpers.SCRIPTS / "autopilot.py").read_text(encoding="utf-8")
    usage = set(re.findall(r'"([a-z-]+)"', re.search(r'report\["error"\] in \{([^}]*)\}', facade).group(1)))
    note = re.search(r"\*\*A non-zero exit stages nothing to review\.\*\*(.*?)\*\*Read the settled", SKILL).group(1)
    exit_2, exit_1 = re.search(r"Exit 2 is (.*?)Exit 1 is (.*?)STOP and report\.", note).groups()
    assert usage and usage < refusals
    assert set(re.findall(r"`([a-z-]+)`", exit_2)) & refusals == usage
    assert set(re.findall(r"`([a-z-]+)`", exit_1)) & refusals == refusals - usage
    assert "`schema_version`" in exit_2


@pytest.mark.parametrize("local_fact", [
    "The packaged `review-stage` call has no `gather-context.sh` step",
    "on a local run, the line you passed as `test_gate_text`",
    "a local run reuses no record",
    "on a local run: the facade's `--verify` call",
    "on a bare-repo home the call refuses with `unsafe-output`",
])
def test_the_review_steps_say_what_a_local_run_does_where_the_source_command_differs(local_fact):
    assert local_fact in SKILL


@pytest.mark.parametrize(("source_wording", "override"), [
    ("omit it for a full review with no `state.work_start_sha`", "The request has no `--since` field"),
    ("straight to this call", "The packaged call takes no path"),
])
def test_each_source_flag_line_kept_verbatim_is_followed_by_what_the_packaged_call_takes(source_wording, override):
    # Step 3 keeps its source flag lines verbatim (the base-share guard in test_procedures_review), so the item that
    # follows must say what the packaged call takes instead.
    start = SKILL.index(source_wording)
    assert override in SKILL[start:start + 900]


def test_the_generic_agent_fallback_dispatches_on_the_staged_prompt_and_blakes_blind_copy():
    registry = flat("review-work-completion/references/agent-registry.md")
    bullet = re.search(r"- \*\*When the named type is unavailable\.\*\*(.*?) - \*\*CLI lanes\*\*", registry)
    assert bullet
    assert "staged prompt" in bullet.group(1)
    assert "blind root" in bullet.group(1)
    assert "route: <persona> generic <model>" in bullet.group(1)


def test_the_uncertified_run_says_where_the_dirty_paths_of_a_refusal_come_from():
    text = flat("work/references/final-verification.md")
    bullet = re.search(r"\*\*Uncertified run \(foreign edits you must not touch\)\.\*\*(.*?)never present it", text)
    assert bullet
    # The helper counts untracked files in full and the index entries `git status` hides (dirty_tree.py).
    assert "git status --short --untracked-files=all" in bullet.group(1)
    assert "git ls-files -v" in bullet.group(1)


COPILOT_FIX_TEXT = {
    "C2-plan-tasks-uses-the-caller-prd-path": (
        "plan-tasks/SKILL.md", "**A PRD path the caller gave** (`prd_path`) is the PRD"),
    "C4-review-generic-agent-route": (
        "review-work-completion/references/agent-registry.md", "route: <persona> generic <model>"),
    "C4-fast-track-generic-agent-route": (
        "fast-track/references/lane-dispatch.md", "route: <persona> generic <model>"),
    "C4-work-generic-agent-route": ("work/references/per-task-review.md", "route: pat generic <model>"),
    "C5-diagnose-names-the-project-root": ("use-codex/SKILL.md", "--diagnose --project-root <project root>"),
    "C8-uncertified-run-in-the-reference": (
        "work/references/final-verification.md", "verification: uncertified (dirty tree: "),
    "C8-uncertified-run-in-the-work-step": ("work/SKILL.md", "verification: uncertified (dirty tree: <paths>)"),
}


@pytest.mark.parametrize("fix", sorted(COPILOT_FIX_TEXT))
def test_each_copilot_review_fix_that_shipped_as_text_keeps_that_text(fix):
    relative, literal = COPILOT_FIX_TEXT[fix]
    assert literal in flat(relative)

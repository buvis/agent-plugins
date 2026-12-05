"""Local procedure helpers: dispatch byte split, replan budget, local task plans,
path bases and Blake's blind staging root."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

from review_stage import BLIND_KINDS

PROMPT_CAP_BYTES = 50000
PROMPT_PLAN_BYTES = 45000
ESTIMATOR_OVERHEAD_TOKENS = 55000
MIN_CONTENT_TOKENS = 10000
REPLAN_BASE_TOKENS = 75000

PLAN_HEADER = "# Local task plan: "
NOT_PERSISTED = "Not persisted: run plan-tasks.persist-tasks with the controller to queue these tasks."
PLAN_FIELDS = (
    "description", "files", "blocked_by", "estimated_tokens", "model", "tier_reason", "rework_of", "plan_expansion",
)
REQUIRED_PLAN_FIELDS = ("model", "tier_reason", "estimated_tokens")


def replan_budget(replan_count: int) -> int:
    if replan_count < 1:
        raise ValueError(f"replan_count must be >= 1, got {replan_count}")
    return max(ESTIMATOR_OVERHEAD_TOKENS + MIN_CONTENT_TOKENS, REPLAN_BASE_TOKENS // 2 ** (replan_count - 1))


def render_dispatch(fixed_text: str, files: dict[str, str], context_text: str) -> str:
    return "\n".join([fixed_text, *(f"FILE {path}\n{content}" for path, content in files.items()), context_text])


def rendered_bytes(payload: str) -> int:
    return len(payload.encode("utf-8"))


def split_by_prompt_bytes(
    fixed_text: str, files: dict[str, str], context_text: str, limit: int = PROMPT_PLAN_BYTES
) -> list[list[str]]:
    def size(group: list[str]) -> int:
        return rendered_bytes(render_dispatch(fixed_text, {path: files[path] for path in group}, context_text))

    if size([]) > limit:
        raise ValueError("fixed and context exceed the limit")
    groups: list[list[str]] = []
    for path in files:
        if size([path]) > limit:
            raise ValueError(f"{path} alone exceeds the limit of {limit} bytes")
        target = next((group for group in groups if size([*group, path]) <= limit), None)
        if target is None:
            groups.append([path])
        else:
            target.append(path)
    for group in groups:
        assert size(group) <= PROMPT_CAP_BYTES, group
    return groups


def render_local_plan(prd_stem: str, tasks: list[dict]) -> str:
    lines = [f"{PLAN_HEADER}{prd_stem}", "", NOT_PERSISTED]
    for number, task in enumerate(tasks, 1):
        lines.append(f"## Task {number}: {task['name']}")
        for field in PLAN_FIELDS:
            if field in task:
                value = task[field]
                # Indent continuation lines so free text never starts a field or task line.
                shown = json.dumps(value) if field in ("files", "blocked_by") else str(value).replace("\n", "\n  ")
                lines.append(f"- {field}: {shown}")
    return "\n".join(lines) + "\n"


def check_local_plan(text: str) -> list[str]:
    problems = []
    if not re.match(rf"{re.escape(PLAN_HEADER)}\S", text):
        problems.append(f"missing header line '{PLAN_HEADER}<prd-stem>'")
    sections: list[tuple[str, list[str]]] = []
    for line in text.splitlines():
        if line.startswith("## Task "):
            sections.append((line[3:], []))
        elif sections:
            sections[-1][1].append(line)
    for heading, body in sections:
        for field in REQUIRED_PLAN_FIELDS:
            if not any(line.startswith(f"- {field}: ") for line in body):
                problems.append(f"{heading}: missing {field}")
    if "state.json" in text:
        problems.append("plan mentions state.json")
    return problems


def resolve_paths(skill_dir: Path, cwd: Path, kind: str, path: str) -> Path:
    if kind == "packaged":
        return (Path(skill_dir) / path).resolve()
    if kind == "artifact":
        top = subprocess.run(
            ["git", "-C", str(cwd), "rev-parse", "--show-toplevel"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        return Path(top) / path
    if kind == "caller":
        return (Path(cwd) / path).resolve()
    raise ValueError(f"unknown path kind: {kind!r}")


def stage_blind_inputs(staged: dict, blind_root: Path) -> dict:
    blind_root = Path(blind_root)
    blake = Path(staged["prompts"]["blake"])
    prompt = blake.read_bytes()
    named = [row for row in staged["artifacts"] if row["path"].encode("utf-8") in prompt]
    for row in named:
        if row["kind"] not in BLIND_KINDS:
            raise ValueError(f"Blake's prompt names non-blind artifact {row['path']} (kind {row['kind']})")
    shared = blake.resolve().parent
    if blind_root.exists():
        raise ValueError(f"blind root already exists: {blind_root}")
    if shared in blind_root.resolve().parents:
        raise ValueError(f"blind root {blind_root} lies inside the shared artifact root {shared}")
    blind_root.mkdir(parents=True)
    files = []
    for row in sorted(named, key=lambda row: len(row["path"]), reverse=True):
        copy = blind_root / Path(row["path"]).name
        shutil.copyfile(row["path"], copy)
        prompt = prompt.replace(row["path"].encode("utf-8"), str(copy).encode("utf-8"))
        files.append(str(copy))
    rewritten = blind_root / blake.name
    rewritten.write_bytes(prompt)
    return {"prompt": str(rewritten), "files": files}

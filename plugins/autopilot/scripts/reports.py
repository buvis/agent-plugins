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

    bound = min(limit, PROMPT_CAP_BYTES)
    if size([]) > bound:
        raise ValueError(f"fixed and context exceed the limit of {bound} bytes")
    groups: list[list[str]] = []
    for path in files:
        if size([path]) > bound:
            raise ValueError(f"{path} alone exceeds the limit of {bound} bytes")
        target = next((group for group in groups if size([*group, path]) <= bound), None)
        if target is None:
            groups.append([path])
        else:
            target.append(path)
    return groups


def render_local_plan(prd_stem: str, tasks: list[dict]) -> str:
    lines = [f"{PLAN_HEADER}{prd_stem}", "", NOT_PERSISTED]
    for number, task in enumerate(tasks, 1):
        # Split on every str.splitlines() break, as check_local_plan does, so no free text starts a line.
        lines.append(f"## Task {number}: {' '.join(str(task['name']).splitlines())}")
        for field in PLAN_FIELDS:
            if field in task:
                value = task[field]
                shown = json.dumps(value) if field in ("files", "blocked_by") else "\n  ".join(str(value).splitlines())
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
    named = []
    for row in staged["artifacts"]:
        forms = {row["path"], str(Path(row["path"]).resolve())}
        used = [form for form in forms if form.encode("utf-8") in prompt]
        if used:
            named.append((row, used))
    for row, _ in named:
        if row["kind"] not in BLIND_KINDS:
            raise ValueError(f"Blake's prompt names non-blind artifact {row['path']} (kind {row['kind']})")
    seen = {blake.name}
    for row, _ in named:
        name = Path(row["path"]).name
        if name in seen:
            raise ValueError(f"two blind inputs share the file name {name}")
        seen.add(name)
    shared = blake.resolve().parent
    if blind_root.exists():
        raise ValueError(f"blind root already exists: {blind_root}")
    if shared in blind_root.resolve().parents:
        raise ValueError(f"blind root {blind_root} lies inside the shared artifact root {shared}")
    blind_root.mkdir(parents=True)
    files = []
    replacements = []
    for row, used in sorted(named, key=lambda pair: len(pair[0]["path"]), reverse=True):
        copy = blind_root / Path(row["path"]).name
        shutil.copyfile(row["path"], copy)
        replacements += [(form, str(copy)) for form in used]
        files.append(str(copy))
    for form, copy in sorted(replacements, key=lambda pair: len(pair[0]), reverse=True):
        prompt = prompt.replace(form.encode("utf-8"), copy.encode("utf-8"))
    rewritten = blind_root / blake.name
    rewritten.write_bytes(prompt)
    return {"prompt": str(rewritten), "files": files}

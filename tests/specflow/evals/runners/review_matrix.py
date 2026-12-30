"""Prepare one host-wide review file and validate its evidence before scoring."""

from __future__ import annotations

import argparse
import random
from pathlib import Path

import run_matrix
import score


def evaluations(record: dict) -> list[tuple[dict, str]]:
    return [
        (score.read_json(p), score.object_id(p.read_bytes()))
        for p in sorted(run_matrix.eval_directory(record["session"]).glob("SR-*.json"))
        if score.read_json(p)["session"] == record["session"]
    ]


def identity(record: dict, results: Path) -> tuple[str, dict]:
    evals = evaluations(record)
    files = score.finished_files(record, results)
    _, digest = score.rubric_evidence(record, evals, files)
    state = record.get("rubricReview", {})
    keys = {
        f"{e['rule']}:{i}"
        for e, _ in evals
        for i, a in enumerate(e["assertions"], 1)
        if a["kind"] == "rubric"
    }
    if not keys:
        return digest, {}
    if state.get("evidenceSha256") != digest or set(state.get("verdicts", {})) != keys:
        raise score.RecordError(
            "missing or stale model judgments: " + record["session"]
        )
    verdicts = {
        k: {field: v[field] for field in ("verdict", "judge", "reason")}
        for k, v in state["verdicts"].items()
    }
    if any(
        not score.valid_decision(v, tested_model=record["model"])
        for v in verdicts.values()
    ):
        raise score.RecordError("invalid model judgment")
    return digest, verdicts


# A `notRun` reason that is itself a recorded host finding (denied tool, or a
# child whose parent failed): the QA log and compatibility report carry it.
RECORDED = (
    "Claude turn did not succeed or requested denied permissions",
    "continuation parent did not finish",
)
BREAKS = score.EVALS.parent / "compatibility/broken-sessions.json"


def latest_paths(results: Path) -> list[Path]:
    paths = []
    for host in run_matrix.HOSTS:
        names = {
            s["name"]
            for root in run_matrix.groups(host)
            for _, s in run_matrix.runner.sessions_for(root)
        }
        for name in sorted(names):
            candidates = list((results / host / name).glob("*.json"))
            if not candidates:
                raise score.RecordError(f"missing record: {host}/{name}")
            paths.append(max(candidates, key=lambda p: int(p.stem)))
    return paths


def catalog(results: Path) -> dict:
    data = {}
    for path in latest_paths(results):
        record = score.read_json(path)
        relative = path.relative_to(results).as_posix()
        reason = str(record.get("notRun") or "")
        if record.get("brokenAt"):
            # A confirmed break fails every eval before rubric scoring. Bind
            # the full failed record to the sample, including the stop turn.
            score.validate_record(record)
            findings = score.read_json(BREAKS)
            finding = findings.get(relative) if isinstance(findings, dict) else None
            digest = score.evidence_digest(record)
            if (
                reason
                or not isinstance(finding, dict)
                or finding.get("recordSha256") != digest
                or not isinstance(finding.get("finding"), str)
                or not finding["finding"].strip()
            ):
                raise score.RecordError("incomplete session: " + relative)
            verdicts = {}
        elif reason.startswith(RECORDED):
            continue  # recorded host finding: no verdicts to review
        elif reason:
            raise score.RecordError("incomplete session: " + relative)
        else:
            digest, verdicts = identity(record, results)
        data[relative] = {
            "host": record["host"],
            "evidenceSha256": digest,
            "verdicts": verdicts,
        }
    return data


def selection(data: dict, previous: dict | None = None) -> dict:
    digest = score.evidence_digest(data)
    if previous:
        if previous.get("evidenceSha256") != digest:
            raise score.RecordError(
                "review batch evidence changed; prepare a new review file"
            )
        return previous
    samples = {}
    for host in run_matrix.HOSTS:
        passes = [
            f"{path}#{key}"
            for path, item in data.items()
            if item["host"] == host
            for key, v in item["verdicts"].items()
            if v["verdict"] == "PASS"
        ]
        samples[host] = sorted(
            random.SystemRandom().sample(passes, min(10, len(passes)))
        )
    return {
        "policy": "host-ten-v1",
        "evidenceSha256": digest,
        "records": data,
        "samples": samples,
        "verdicts": {},
    }


def required(batch: dict, host: str) -> tuple[set[str], bool]:
    data = batch["records"]
    all_keys = {
        f"{path}#{key}": v
        for path, item in data.items()
        if item["host"] == host
        for key, v in item["verdicts"].items()
    }
    passes = {k for k, v in all_keys.items() if v["verdict"] == "PASS"}
    sample = batch["samples"][host]
    if (
        len(sample) != min(10, len(passes))
        or len(set(sample)) != len(sample)
        or not set(sample) <= passes
    ):
        raise score.RecordError("invalid host-wide sample")
    reviews = batch["verdicts"]
    for key, review in reviews.items():
        if key in all_keys and not score.valid_decision(review, human=True):
            raise score.RecordError("invalid human review")
    wrong = sum(
        k in reviews and reviews[k]["verdict"] != all_keys[k]["verdict"] for k in sample
    )
    manual_all = 10 * wrong > len(sample)
    keys = (
        set(all_keys)
        if manual_all
        else set(sample) | {k for k, v in all_keys.items() if v["verdict"] == "FAIL"}
    )
    return keys, manual_all


def reuse_reviews(batch: dict, previous: dict) -> None:
    """Keep only requested decisions for the same record, evidence and model verdicts."""
    records = previous.get("records")
    if (
        previous.get("policy") != batch["policy"]
        or not isinstance(records, dict)
        or previous.get("evidenceSha256") != score.evidence_digest(records)
        or not isinstance(previous.get("verdicts"), dict)
    ):
        raise score.RecordError("invalid previous review batch")
    if records == batch["records"]:
        raise score.RecordError("unchanged evidence: resume the existing review file")
    for host in run_matrix.HOSTS:
        for key in required(batch, host)[0]:
            path, _ = key.rsplit("#", 1)
            if (
                records.get(path) == batch["records"][path]
                and key in previous["verdicts"]
            ):
                batch["verdicts"][key] = previous["verdicts"][key]


def review_path(results: Path, filename: str) -> Path:
    path = results / score.safe_path(filename)
    if not path.resolve().is_relative_to(results.resolve()):
        raise score.RecordError("review file leaves results root")
    return path


def for_record(record: dict, results: Path, filename: str) -> dict:
    batch = score.read_json(review_path(results, filename))
    data = catalog(results)
    if (
        batch.get("policy") != "host-ten-v1"
        or batch.get("evidenceSha256") != score.evidence_digest(data)
        or batch.get("records") != data
    ):
        raise score.RecordError("stale batch review")
    digest = (
        score.evidence_digest(record)
        if record.get("brokenAt")
        else identity(record, results)[0]
    )
    matches = [
        p
        for p, item in data.items()
        if item["host"] == record["host"] and item["evidenceSha256"] == digest
    ]
    if len(matches) != 1:
        raise score.RecordError("record absent or ambiguous in review batch")
    prefix = matches[0] + "#"
    keys, manual_all = required(batch, record["host"])
    all_keys = {f"{p}#{k}" for p, item in data.items() for k in item["verdicts"]}
    if not set(batch["verdicts"]) <= all_keys:
        raise score.RecordError("unknown human verdict key")
    # Every record remains pending until the whole host's required review is complete.
    complete = keys <= batch["verdicts"].keys()
    local = [k.removeprefix(prefix) for k in keys if k.startswith(prefix)]
    if not complete:
        local = sorted(data[matches[0]]["verdicts"])
    return {
        "evidenceSha256": digest,
        "batchFile": filename,
        "sample": [
            k.removeprefix(prefix)
            for k in batch["samples"][record["host"]]
            if k.startswith(prefix)
        ],
        "manualAll": manual_all,
        "required": local,
        "verdicts": {
            k.removeprefix(prefix): v
            for k, v in batch["verdicts"].items()
            if k.startswith(prefix)
        },
        "complete": complete,
    }


def judge_new_records(paths: list[Path], results: Path, model: str) -> None:
    for path in paths:
        record = score.read_json(path)
        # Scoring a linked peer checks the old batch before the new run can
        # receive a judgment. The catalog checks all peers after this pass.
        if record.get("rubricReview", {}).get("batchFile") or record.get("notRun"):
            continue
        score.score_record(
            record,
            run_matrix.eval_directory(record["session"]),
            results=results,
            judge_model=model,
        )
        score.write_json(path, record)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=score.EVALS / "results")
    parser.add_argument("--review-file", default="review.json")
    parser.add_argument("--reuse-from", help="previous review file for a new batch")
    parser.add_argument("--judge-model")
    args = parser.parse_args(argv)
    try:
        path = review_path(args.results, args.review_file)
        paths = latest_paths(args.results)
        if args.judge_model:
            judge_new_records(paths, args.results, args.judge_model)
        previous = score.read_json(path) if path.exists() else None
        batch = selection(catalog(args.results), previous)
        if args.reuse_from and previous is None:
            reuse_reviews(
                batch, score.read_json(review_path(args.results, args.reuse_from))
            )
        batch["batchFile"] = args.review_file
        batch["instructions"] = (
            "Read each required record and its eval rubric. Add each required key under verdicts with verdict PASS or FAIL, judge human:developer, and a nonempty reason. Never edit the catalog or samples."
        )
        batch["required"] = sorted(
            {key for host in run_matrix.HOSTS for key in required(batch, host)[0]}
        )
        score.write_json(path, batch)
        pending = set(batch["required"]) - batch["verdicts"].keys()
        print(
            f"{path}: {len(pending)} of {len(batch['required'])} human verdicts pending"
        )
        code = 0
        for record_path in paths:
            record = score.read_json(record_path)
            code = max(
                code,
                score.score_record(
                    record,
                    run_matrix.eval_directory(record["session"]),
                    results=args.results,
                    reviews={"batchFile": args.review_file},
                ),
            )
            score.write_json(record_path, record)
        return code
    except (OSError, ValueError, score.RecordError) as error:
        print(f"review: {error}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

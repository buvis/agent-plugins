# Live evaluation matrix

The approved 00009 matrix runs every session on Claude Code and the nine named
smoke sessions on Codex and kiro-cli, including continuation dependencies.
`runners/run_matrix.py --dry-run` prints the exact groups without launching hosts.
Supplemental task scenarios live in `scenarios/<session>/`; the batch selects that
eval folder, preserving the original rule-inventory evals at this directory root.

Run only in a developer terminal outside run-agent, after committing all inputs.
The batch probes each host, writes `frozen-inputs.json`, runs independent groups
through failures, then captures the one-order handoff and external-edit trace.
Codex and Kiro each use a private home. Sign in when prompted for each
probe and session group. The runner copies no active credentials. Kiro uses
a separate `HOME` because its CLI can discover personal skills outside
`KIRO_HOME` even with default resource inheritance off.
A group whose first session collected no reply runs once
more; a scored failure never runs again. Exit 1 includes pending human
review; it is not a release certificate. Inspect the summary and retained records.
Failed or broken parents block children; pending human review alone does not.

To run chosen groups only, repeat `--host <host>` and `--session <name>`. A
session runs as its whole group, on each chosen host that has it. Such a run
skips the handoff and labels its summary `selected`; give it its own `--proofs`
folder so that it does not replace the full-run summary.

`--handoff` runs the handoff first, with its own probes of all three hosts under
`<proofs>/handoff/`, and then the chosen sessions. Use it with `--host` to get
the handoff and one host's sessions from one run; the handoff sign-ins then come
in the first minutes. The batch stops at the start when Claude is needed and the
setup sign-in variable is not set in the terminal. A failed probe is printed at
once, not only in the table.

After a collector failure, use
`python3 -B tests/specflow/evals/runners/run_matrix.py --diagnostic --out docs/dev/tmp/specflow/results`
in that same developer terminal. This runs each host's fresh probe, the
four-turn conversion session, and the handoff sequence if every fresh probe
passes. Expect up to three sign-ins each for Codex and Kiro. It writes under `diagnostic/` in
both the output and proof folders, so it does not replace full-matrix evidence.
The summary and input manifest label this diagnostic scope; it cannot complete
the release gate. Keep the prior full-run records until their findings are resolved.

Boundary failures now name the mismatching proof fields. Package mismatches
retain relative names, modes and object ids, without file contents; package
identity is checked after every turn as well as before launch. A failed probe
cannot reuse an old proof for the handoff. Permission failures retain denied
tool names without their arguments. Hosts receive the installed package path
and a `python3 -B` helper command; external-edit handoff steps stay outside the
workflow. Session preconditions accept an explicit choice/confirmation request
without requiring question-mark punctuation; the behavioral eval assertions
still judge question count and dialogue quality.

The frozen-input check excludes generated `evals/results/`, using Git's
[exclude pathspec](https://git-scm.com/docs/gitglossary.html#Documentation/gitglossary.txt-aiddefpathspecapathspec),
and reports each changed input path. Scratch output remains recommended before
privacy inspection. Changing runner code requires new host proofs. Changing
sessions requires fresh records and review evidence for those sessions.

After collecting records, use `review_matrix.py --judge-model EXPLICIT_MODEL` to
judge rubrics and prepare `results/review.json`. Use a judge model different from
every host model. The file lists every required human decision across all hosts.
Read the referenced transcript and eval rubric, then add PASS/FAIL, human identity
and evidence-based reason under `verdicts`. Do not edit samples or catalog data.
Re-run `review_matrix.py --review-file review.json` to apply completed decisions.
More than 10 percent disagreement escalates that host's entire rubric set.
Source changes invalidate the batch; no review is invented or silently waived.

After a selected rerun, keep the old review file. Judge the new records and
start a new batch with `review_matrix.py --judge-model EXPLICIT_MODEL
--review-file review-next.json --reuse-from review.json`. This draws a new
host sample and copies only required decisions whose record path, evidence
digest, assertion and model decisions still match. Review the remaining keys
in `review-next.json`. Use `--review-file review-next.json` for subsequent
passes to keep its sample and apply edits. Use the existing file when the
evidence has not changed.

A broken session fails every eval at the first unanswered turn. Review the
script and transcript before assigning the cause. For a confirmed host
failure, record the results-relative path, `score.evidence_digest(record)`
and finding in [broken-sessions.json](../compatibility/broken-sessions.json).
The batch includes that failed record with no rubric decisions. It still
returns exit 1. A new or changed break blocks review until triaged.

Recheck eligibility for each record using its frozen session candidate and the
matching host proof through `score.py --candidate ... --boundary-proof ...`.
Use `--evals scenarios/SESSION` for supplemental scenarios. A passed score alone
is insufficient: require `releaseEvidence: true`, fresh inputs, clean measured
instructions, completed human review, and passing shared-session comparisons.
Run compatibility tests against the stored conversion records. Inspect every
record for secrets and absolute machine paths before commit. Kernel read tracing
is out of scope; unknown reads remain `notMeasured` and do not block release.

Source-skill parity and retirement gates moved to spec 00023-skill-parity.
No personal skill retires from this matrix.

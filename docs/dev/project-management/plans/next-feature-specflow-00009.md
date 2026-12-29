Scope: Validate specflow across hosts for spec 00009 and document compatibility findings.

1. Make sure you can be around here for 2 hours: Run python3 -B tests/specflow/evals/runners/run_matrix.py --proofs docs/dev/tmp/specflow/full-proofs. DONE 2026-12-13.
2. Sign in each time Codex asks. DONE 2026-12-13.
3. Wait for the table of host, session and exit code. Exit 1 is expected while rubrics have no human verdict. DONE 2026-12-13.
4. Tell me the run is finished. DONE 2026-12-13.
5. Run the three live matrix runs of the 2026-12-14 report: Kiro, Codex, Claude with handoff (waiting for the user) DONE 2026-12-17.
   Commands: Kiro `--host kiro-ide --session requirements-review` to `smoke7-proofs`; Codex `--host codex` with `design-review`, `requirements-review`, `resume-after-intake` to `smoke6-proofs`; then `--handoff --host claude-code` to `full4-proofs`. Export `CLAUDE_CODE_OAUTH_TOKEN` first. Inputs frozen at `bccc14e` (CI green). Watchers wake the session.
   Progress: Kiro run (smoke7) DONE 2026-12-17, recorded in the QA log (SR-RVR-025 unstable). Codex run (smoke6) DONE 2026-12-17, probe passed, recorded in the QA log. Claude handoff run (full4) DONE 2026-12-17, recorded in the QA log: four sessions broken by narrow `expects` (repaired), three denied-tool `notRun`, about 20 HOST failures to triage.
   Codex probe stalled 600 s after a good sign-in on 2026-12-14 (smoke5, cause unknown). If it repeats, add a bounded probe-output diagnostic to the runner.
6. Decide: how a child session with no record counts (Claude and Kiro resume-after-intake, blocked by a recorded SR-INT-004 host finding) in the changed completion criterion (waiting for the user, after the live runs) DONE 2026-12-20.
   Decided 2026-12-20: count them as recorded findings (denied tool, failed parent) in the compatibility report; `review_matrix.catalog` skips them (commit fbccc64). Put the rule in the tasks.md criterion edit (step 11).
7. Fix purge-devtmp to keep assets of open specs DONE 2026-12-29.
   Do: keep `docs/dev/tmp` assets of open spec numbers when it purges.
   Evidence: on 2026-12-05 23:09 it moved 30 `docs/dev/tmp/specflow/` items of spec 00009 to `.trash/2026-12-05/` (725 manifest rows). `PRD_NUM` and `live_prd_numbers` in `~/.agents/skills/purge-devtmp/scripts/purge_devtmp.py` read only `prds/{backlog,wip,hold}`; open specs under `.kiro/specs` or `docs/dev/project-management/specs` are not read. `full3-proofs` is still in place on 2026-12-13 and can move at the next run.
>>> 8. Tally records, triage failures and rerun only repaired groups (waiting for smoke9 results)
   Wait check: `test -s docs/dev/tmp/specflow/smoke9-proofs/matrix-summary.json`
   [Review and repairs](../intake/processed/specflow/00009-cross-host-validation/qa-log.md#step-8-review-and-repairs-2026-12-29-2258-prague), 2026-12-29. Kiro Opus 5.5 judged SR-INT-007 a host failure. SR-SKL-013 and SR-REQ-049 pass. Do not rerun late-profile-trigger.
   Completed review-4.json with 454 decisions. Before repairs, 426 scores passed, 432 failed and seven sessions had no scores.
   Commit 8be9b4d0 repaired five evals. Run only these groups from a developer terminal outside run-agent. Check each summary, probe and new record.
   [Both smoke8 probes failed](../intake/processed/specflow/00009-cross-host-validation/qa-log.md#step-8-design-review-probes-2026-12-29-2319-prague). Neither review started. Keep the failed proof. Commit 8bff11c6 fixes Kiro version capture and isolates its user home.
   First, use Codex CLI 0.172.0 with the same model and fresh probes. Sign in to Codex and Kiro when prompted by `PATH="$HOME/.local/share/mise/installs/aqua-openai-codex/0.172.0/bin:$PATH" python3 -B tests/specflow/evals/runners/run_matrix.py --host codex --host kiro-ide --session design-review --proofs docs/dev/tmp/specflow/smoke9-proofs`.
   After the Claude Code quota resets on 2027-01-03 at 10:00 Prague time, export CLAUDE_CODE_OAUTH_TOKEN and run `python3 -B tests/specflow/evals/runners/run_matrix.py --host claude-code --session completion-reopened-requirements --session intake-nested-project --session review-walkthrough --session review-specs --session design-review --proofs docs/dev/tmp/specflow/full8-proofs`.
   Judge fresh evidence only. Keep the prior batches. Prepare review-5.json with `review_matrix.py --review-file review-5.json --reuse-from review-4.json`. Apply required decisions, check escalation, rescore and triage the new results.
9. Add the human verdicts to review.json (waiting for the user to judge) DONE 2026-12-29.
   Why: the model judge pass is done; the review policy needs human verdicts on ONE review file.
   Done 2026-12-25: the judge pass ran with `claude-opus-5-6` (791 model verdicts stored). `tests/specflow/evals/results/review.json` lists 453 required human verdicts (every model FAIL plus 10 sampled PASS per host). Three runner faults were fixed on the way: reply parse (5fbc7b5f), call budget and timeout (the $1 cap fell short on 370 KB Codex records), prompt on stdin (argument list too long).
   Done 2026-12-29: all 453 keys have a verdict (`judge` `human:developer`). The developer decided in chat that no proof means FAIL, and let the agent decide clear cases; 5 keys were decided by the developer directly, one was overruled to PASS (SR-RVC-063:3). The 30 sampled PASS match the model, so no host list widened. Rescoring ran 2026-12-29 (exit 1: failing scores remain, as expected). Scores: claude-code 505 (255 failing), codex 177 (84), kiro-ide 176 (93); 7 records have no scores (recorded findings).
10. Write the Outcomes, the T-058 deferral and the compatibility reports
   Do: Outcomes for T-051, T-052, T-053, T-055, T-057, T-081; record the T-058 deferral to spec 00023; update the compatibility reports with each HOST finding (host, model, rule, evidence), including the six recorded sessions.
11. Edit the tasks.md line 210 criterion and get the tasks re-approval (waiting for the user)
   Wait check: ask: has the developer approved the edited tasks.md criterion?
   Do: the criterion allows recorded host findings, counts sessions with no scorable record as recorded findings, and keeps unjudged rubrics, collection failures and untriaged failures as blockers.
12. Validate, clean up, push, watch CI green, hand off the completion review
   Do: validate the completion criteria; remove private batch folders (`/private/tmp/specflow-evals-*`, legacy `docs/dev/tmp/specflow/evals/`); push; watch CI; hand off the completion review to a fresh session.
13. Rerun three Claude sessions after the eval repairs: convert-prd-adopted, convert-prd-new, intake-third-unknown-keep-quick (waiting for the user) DONE 2026-12-17.
   Export `CLAUDE_CODE_OAUTH_TOKEN`, then `run_matrix.py --host claude-code` with one `--session` for each of the three, `--proofs docs/dev/tmp/specflow/full6-proofs`. Inputs frozen at `81d6aa3`. The 2026-12-17 rerun (full5) scored design-reuse and review-specs. Seven failures still have no triage record (QA log, 2026-12-17).

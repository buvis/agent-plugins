1. Make sure you can be around here for 2 hours: Run python3 -B tests/specflow/evals/runners/run_matrix.py --proofs docs/dev/tmp/specflow/full-proofs. DONE 2026-12-13.
2. Sign in each time Codex asks. DONE 2026-12-13.
3. Wait for the table of host, session and exit code. Exit 1 is expected while rubrics have no human verdict. DONE 2026-12-13.
4. Tell me the run is finished. DONE 2026-12-13.
5. Run the three live matrix runs of the 2026-12-14 report: Kiro, Codex, Claude with handoff (waiting for the user) DONE 2026-12-17.
   Commands: Kiro `--host kiro-ide --session requirements-review` to `smoke7-proofs`; Codex `--host codex` with `design-review`, `requirements-review`, `resume-after-intake` to `smoke6-proofs`; then `--handoff --host claude-code` to `full4-proofs`. Export `CLAUDE_CODE_OAUTH_TOKEN` first. Inputs frozen at `bccc14e` (CI green). Watchers wake the session.
   Progress: Kiro run (smoke7) DONE 2026-12-17, recorded in the QA log (SR-RVR-025 unstable). Codex run (smoke6) DONE 2026-12-17, probe passed, recorded in the QA log. Claude handoff run (full4) DONE 2026-12-17, recorded in the QA log: four sessions broken by narrow `expects` (repaired), three denied-tool `notRun`, about 20 HOST failures to triage.
   Codex probe stalled 600 s after a good sign-in on 2026-12-14 (smoke5, cause unknown). If it repeats, add a bounded probe-output diagnostic to the runner.
6. Decide: how a child session with no record counts (Claude and Kiro resume-after-intake, blocked by a recorded SR-INT-004 host finding) in the changed completion criterion (waiting for the user, after the live runs)
   A child cannot start while its parent has a deterministic failure (`continuation_ready`), and `review_matrix.catalog` refuses a latest record that is `notRun`. Options come with the criterion edit in tasks.md line 210; see the QA log, section of 2026-12-11.
7. Fix purge-devtmp so it keeps docs/dev/tmp assets of open spec numbers (waiting for a session in buvis/agent-skills)
   Evidence: on 2026-12-05 23:09 it moved 30 `docs/dev/tmp/specflow/` items of spec 00009 to `.trash/2026-12-05/` (725 manifest rows). `PRD_NUM` and `live_prd_numbers` in `~/.agents/skills/purge-devtmp/scripts/purge_devtmp.py` read only `prds/{backlog,wip,hold}`; open specs under `.kiro/specs` or `docs/dev/project-management/specs` are not read. `full3-proofs` is still in place on 2026-12-13 and can move at the next run.
8. Tally the new records, triage each failure, rerun only groups that a repair changed
9. Run the model judge pass and write ONE review file for the human verdicts (waiting for the user to judge)
10. Write Outcomes for T-051, T-052, T-053, T-055, T-057, T-081, the T-058 deferral to spec 00023, and the compatibility reports
11. Edit the tasks.md completion criterion (line 210) for recorded host findings and get the tasks re-approval (waiting for the user)
12. Validate the completion criteria, remove private batch folders, push, watch CI green, hand off the completion review to a fresh session
13. Rerun three Claude sessions after the eval repairs: convert-prd-adopted, convert-prd-new, intake-third-unknown-keep-quick (waiting for the user) DONE 2026-12-17.
   Export `CLAUDE_CODE_OAUTH_TOKEN`, then `run_matrix.py --host claude-code` with one `--session` for each of the three, `--proofs docs/dev/tmp/specflow/full6-proofs`. Inputs frozen at `81d6aa3`. The 2026-12-17 rerun (full5) scored design-reuse and review-specs. Seven failures still have no triage record (QA log, 2026-12-17).

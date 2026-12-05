# Review 01: PRD 00097, branch bugfix/bootstrap-recovery-race

Date: 2026-12-05. Range: `origin/master...d24708c` (06798f7 fix, da4dca4 ruff, d24708c re-seal).
Lenses: Alice (consensus), Blake (blind, PRD only), Bob (doubt + de-slop). This was an informal pass, not the canonical gate. The orchestrator called the `autopilot:alice`, `autopilot:blake` and `autopilot:bob` subagents directly instead of through `/autopilot:review-work-completion`. Because of that, `render_prompt.py` did not fill `{RUBRIC}` and the other placeholders, and Bob ran as a Claude subagent, not through the codex CLI. There are no B-rule verdicts, and Bob scored his own reading of R1-R5. The empty placeholders came from this misuse, not from a defect in the plugin. The canonical review still has to run.

## Verdict

No CRITICAL or HIGH findings. All three lenses agree on the root cause. In a create-only publish (`store.py:484-492`), `os.link(temp, state.json)` comes before `unlink(temp)`, so `st_nlink == 2` for a short time. Two lock-free inspections saw this as unsafe: `paths.resolve_project_root` and `PrivateLayout.__enter__`. `protocol.execute` then mapped the error to `recovery_required`. Every other `st_nlink` check runs under the store lock.

## Evidence (run)

- `test_controller_bootstrap.py`: 23 OK (orchestrator, Alice, Blake).
- The new race test is red on origin/master. Both halves raise `StateIOError` (Alice, git-archive overlay). Blake confirmed it with `attempts=1`.
- `test_controller_*.py`: 287 ran. There were 8 ImportErrors (pytest and jsonschema are missing in this interpreter) and no failures.
- Stress: Blake ran 8x25 loops (800 calls), Alice ran 8x20 loops (640 calls). Both gave `bad 0`.
- `scripts/validate.py` passes. Pin hashes in `tools/autopilot/source-map.json` and both receipts match HEAD bytes.

## Findings and dispositions

| # | Sev | Finding | Lenses | Disposition |
|---|-----|---------|--------|-------------|
| 1 | MEDIUM | The PRD Phase 0 acceptance is unmet. The commit message and the test docstring do not name the raise file:line (`paths.py:47/49/62/97`, `actors.py:176-180`) or the interleaving. | Alice, Blake, Bob | Deferred. Amend the test docstring in the next change. The commit message would need a history rewrite, so record the site in the PRD when you close it. |
| 2 | MEDIUM | The race test calls `paths`/`actors` directly, not the CLI. A third lock-free site would not turn it red. | Bob, Blake (LOW) | Accepted. The PRD allows the smallest seam, and lock analysis found no third site. |
| 3 | LOW | The wait is time-bound (1 s), not event-bound. If the publisher stalls for more than 1 s between link and unlink, the loser still answers `recovery_required`. | Alice, Blake | Accepted. The window is two syscalls. The alternative (LOCK_SH for readers) breaks the lock-free design. |
| 4 | LOW | A persistent extra link now fails after about 1 s, or about 2 s across both inspections. The CHANGELOG says "up to one second". | Alice, Bob | Deferred. Correct the wording in the next CHANGELOG touch. |
| 5 | LOW | `retry_link_count` returns `object`, so `resolve_project_root -> Path` fails type checks. Fix: `def retry_link_count[T](action: Callable[[], T]) -> T`. With `attempts <= 0`, it returns `None` silently. | Alice, Bob | Deferred (needs a pin re-seal). |
| 6 | LOW | `_enter_once` returns `self` and annotates `-> PrivateLayout`. The caller discards the value. | Bob | Deferred, with #5. |
| 7 | LOW | The race test duplicates its link and timer setup, and the second half depends on the first half blocking. The margin is 0.3 s against 1 s. | Alice, Blake, Bob | Deferred. Split it into two tests and use a 0.1 s timer. |
| 8 | LOW | The scope differs from the PRD, which says to edit only the file that holds the raise site. The fix edits `store.py`, `paths.py` and `actors.py`. | Alice, Blake, Bob | Accepted. The PRD allows other files when the site is elsewhere. Record the deviation in the PRD when you close it. |
| 9 | LOW | There is an extra blank line before `bootstrapped_state`. | Bob | Rejected. ruff passes (da4dca4). This is cosmetic. |

## Not run

- PRD success metric: 100 consecutive runs of the existing test under load. The stress runs above are the proxy.
- The 8 controller test modules that need pytest and jsonschema.

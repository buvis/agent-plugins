---
prd: docs/dev/project-management/prds/wip/00085-autopilot-worktree-prd-scope-v1.md
review: 1
date: 2026-11-29
head_sha: 15cefa9858c7c6f7fcb59dec68a2a0007c5d41c1
reviewers: alice,blake,bob
agents:
  alice: available
  blake: available
  bob: available
  carl: unavailable
dispatch_rows:
  bob: 6db6e068
---

# Review: 00085-autopilot-worktree-prd-scope-v1

Diff range: `f2358090f7cf9ad752e633ebc8d230ae7ca1cdf4..15cefa9858c7c6f7fcb59dec68a2a0007c5d41c1`

codex_rung_guard: not fired
provider_review_guard: satisfied
autocodex_alice_anthropic_receipt: /Users/bob/git/src/worktrees/agent-plugins/ap00085-worktree-prd-scope/docs/dev/project-management/autopilot/reports/00085-review-1/alice-output.txt.receipt.json
autocodex_blake_anthropic_receipt: /Users/bob/git/src/worktrees/agent-plugins/ap00085-worktree-prd-scope/docs/dev/project-management/autopilot/reports/00085-review-1/blake-output.txt.receipt.json
autocodex_bob_anthropic_receipt: /Users/bob/git/src/worktrees/agent-plugins/ap00085-worktree-prd-scope/docs/dev/project-management/autopilot/reports/00085-review-1/bob-output.txt.receipt.json

The actual-model provider guard supersedes the legacy Codex guard. Eve did not run.
All three required reviewers ran independently through Kiro, Claude Opus 5.5,
xhigh. Complete raw outputs, raw JSONL, stderr, hashes and session receipts are
retained beside the prompts. Every process was awaited; no policy denial occurred.
Carl's optional wrapper exited 3 before starting a backend (nested guard);
no guard was removed, output reused or permanent batch latch set.

## Review preparation and verification

Installed review-stage ran once with the specified fresh unfiltered gate.
Native result: 2460 passed, 1 xfailed, 0 failed/skipped, exit 0, 550.51 seconds.
AP00020 remains the existing strict expected failure, not an excluded test.
The installed verifier wrote its own current record; no record was fabricated.
Validator: four packages and 16 skills. Validator unit tests: 59 passed.
Schema and all five completed task counts are valid. Fail-first replay:
five touched tests failed against base; one new test file could not collect
against base. No tautological shapes found among 70 inspected test functions.

All 19 implementation evidence hashes were rechecked. Observed implementors
are OpenAI gpt-6.1-sol and gpt-6-astra, including test authors and repairs.
Cycle 1 audit was regenerated without changing attempts or launcher identity.
review-route required Anthropic. Prompt sizes: Alice 8263, Blake 22905,
Bob 15704 bytes. Rubrics and personas came from installed render_roster.
Blake received PRD and gate only. Bob's context excludes the design document.
Read/glob/grep replaced shell examples under the authorized host transport.

The generated map remains outside model context. Complete changed map patch
is 24752 bytes. Deterministic full-document comparison verified unchanged 990
resource edges; only assets and authored_file_owners differ (143 to 144 and
69 to 70). Full unfiltered work diff remains on disk in 00085-review-1;
product.diff contains every product/test/tool hunk, and diff-manifest.json
accounts for every other evidence path. No review scope exemption was added.
The source inlined-Bob transport is replaced by host-authorized read tools
and bounded evidence, preserving the complete persona and all R/D rules.

## Consolidated Findings

| Ref | Consensus | Severity | Issue | File | Found By |
|-----|-----------|----------|-------|------|----------|
| R1 | [2/3] | 🟡 | A scope file that is a dangling symlink reads as an absent scope. `path.read_text` raises `FileNotFoundError` for a symlink whose target is missing, and `read_scope` returns `None`. The main checkout then runs unscoped selection, and `scope show` prints `"scope": null`. Symlinked scope files are a supported case (see `test_scope_file_path_keeps_symlink_at_git_path`), and the design says unreadable files must fail closed. Fix: on `FileNotFoundError`, raise `ScopeError` when `path.is_symlink()` is true, and add a test for it | plugins/autopilot/controller/autopilot_state/scope.py:56 | ALICE, BOB |
| R2 | [2/3] | 🟡 | `read_scope` uses `Path.read_text`, which turns a lone `\r` into a newline. `# note\r00002-x.md` then activates `00002-x.md` and shifts error line numbers. This contradicts the CHANGELOG claim "tied to physical newlines" and differs from readers of the public format that split only on LF. | plugins/autopilot/controller/autopilot_state/scope.py:56 | ALICE, BOB |
| R3 | [3/3] | 🟡 | main.py repeats the scope grammar regex inline (`re.fullmatch(r"[0-9]{5}-[A-Za-z0-9_.-]+\.md", ...)`), so it can drift from `scope._PRD_NAME`. Its error, "invalid PRD file name", does not name the rejected basename. Separately, the `write_scope` error says "autopilot scope file <path> is not a PRD file name", which blames the file instead of the name. Fix: expose one validator in scope.py that raises a message naming the bad basename, call it for add and remove, and drop `import re` | plugins/autopilot/controller/main.py:54 | ALICE, BLAKE, BOB |
| R4 | [3/3] | 🟡 | CHANGELOG files three entries for the unreleased scope feature under "Fixed". These are the explicit-root/cwd entry, the "Apply each checkout's PRD scope…" entry and the physical-newline/symlink entry. Users will read them as fixes to released behavior. The second entry also repeats the Added "per-worktree PRD scope files…" entry. Fix: fold all three into the two Added bullets | plugins/autopilot/CHANGELOG.md:11 | ALICE, BLAKE, BOB |
| R5 | [2/3] | 🟡 | `git`, `selection_tree`, `ROOT` and `CONTROLLER` are byte-identical copies in both test modules. | tests/autopilot/test_controller_scope.py:20 | ALICE, BOB |
| R6 | [3/3] | ⚪ | The PRD names the test `test_scope_file_invalid_line_errors`, but it exists only as `test_scope_file_invalid_line_errors_name_path_and_physical_line`. The `-k` filter still matches, but the PRD's named-symbol list does not | tests/autopilot/test_controller_scope.py:109 | ALICE, BLAKE, BOB |
| R7 | [2/3] | 🟡 | The PRD isolation scenario says a scope must not be seen by the main checkout "or a second worktree". The test creates only one linked worktree, so linked-to-linked isolation is not pinned. | tests/autopilot/test_controller_scope.py:46 | BLAKE, BOB |
| R8 | [3/3] | 🟡 | The `prd.enter` reducer ignores the scope. It picks with `select(_present(wip, candidates), _present(backlog, candidates))` from a list the caller supplies. `select_eligible` is not a protocol operation or a CLI command, so a host that runs out of process cannot reach the scoped selection. Such a host must carry its own selection rule, which defeats the PRD success metric and the exit criterion "a loop in a scoped worktree can only pick a scoped PRD". Fix: apply `filter_candidates` (and the refusal) in `enter`, or record this gap durably against host wiring PRD 00016 | plugins/autopilot/controller/autopilot_state/lifecycle.py:439 | ALICE, BLAKE, BOB |
| R9 | [2/3] | 🟡 | Running `scope remove` when no scope file exists creates an empty scope file. That silently changes an unscoped checkout to "nothing to run": the main checkout drains everything, and a linked worktree drains its sole `wip/` PRD. The spec says only `add` creates the file and that `remove` "keeps" a file that becomes empty. A test locks this behavior in (`test_scope_command_remove_absent_scope_creates_deliberate_empty_scope`). | plugins/autopilot/controller/main.py:57 | BLAKE, BOB |
| R10 | [2/3] | ⚪ | `write_scope` has three weak points. It does not fsync before `os.replace`, so a crash can leave an empty scope (this fails closed, to drained). `add` and `remove` run read-modify-write with no lock, so a concurrent Runway write can be lost. The temp file is created mode 0600, which replaces the old file's mode. | plugins/autopilot/controller/autopilot_state/scope.py:92 | BLAKE, BOB |
| R11 | [2/3] | ⚪ | I could not verify the Phase 2 exit criterion `python3 scripts/validate.py` because shell use is prohibited. I found no record that it ran. | N/A | BLAKE, BOB |
| R12 | [1/3] | 🟡 | No test covers the temp-file cleanup when a write fails. `test_scope_file_write_failure_preserves_existing_scope` checks only the old bytes. `selection_tree` skips `.git/`, so a leftover `.git/.autopilot-scope-*` file goes unseen, and removing the `finally: unlink` would not fail any test. Fix: assert that `path.parent.glob(".autopilot-scope-*")` is empty after the forced `os.replace` failure | tests/autopilot/test_controller_scope.py:209 | ALICE |
| R13 | [1/3] | ⚪ | The tests that expect git inspection to fail assume `tmp_path` is not inside any git repository. If TMPDIR sits under a repository, git finds the parent repo and the tests break. Fix: set `GIT_CEILING_DIRECTORIES` to `tmp_path.parent` with monkeypatch | tests/autopilot/test_controller_scope.py:147 | ALICE |
| R14 | [1/3] | ⚪ | The README does not say that `scope add` and `scope remove` rewrite the file as sorted names only. Comments that Runway or another tool wrote are dropped on the first command write | plugins/autopilot/README.md:475 | ALICE |
| R15 | [1/3] | 🟡 | The refusal message tells the user to run `autopilot scope add <basename>`, but no `autopilot` executable exists (there is no `plugins/autopilot/bin`). The real command is `python3 <root>/controller/main.py --json scope add`, and it fails without `--json`. The fix hint that the Risks section relies on cannot be run as printed. The PRD dictates the message text, so this is partly a PRD gap. | plugins/autopilot/controller/autopilot_state/lifecycle.py:267 | BLAKE |
| R16 | [1/3] | ⚪ | Each scope subcommand adds a `--project-root` option that the spec does not list (the spec says "run in the project root"). The CHANGELOG also records this option under Fixed. | plugins/autopilot/controller/main.py:43 | BLAKE |
| R17 | [1/3] | ⚪ | `filter_candidates`, which is an export, raises `ScopeRefusal` with a non-spec message ("unscoped linked worktree has multiple WIP PRDs"). Only the `select_eligible` wrapper produces the specified message, so a direct caller gets different text. | plugins/autopilot/controller/autopilot_state/scope.py:110 | BLAKE |
| R18 | [1/3] | ⚪ | `select_eligible` now raises `ScopeError` in a project root that is not a git repository, where PRD 00019 selection used to work. The README documents this fail-closed change, but the spec does not mention it. | plugins/autopilot/controller/autopilot_state/lifecycle.py:259 | BLAKE |
| R19 | [1/3] | ⚪ | The 00014 host receipt was rewritten in place: its delivery identity is now AP00085 and it has a new `package_revision`. The spec says "without changing historical receipts". An archived copy sits in `00085-build/historical/`, but the live file is still changed. | docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:9 | BLAKE |
| R20 | [1/3] | ⚪ | The `__all__` list repeats the 10 imported command-test names. No linter in this repo needs it, and pytest collects imported tests without it. | tests/autopilot/test_controller_scope.py:665 | BOB |
| R21 | [1/3] | ⚪ | The README "Runtime and commands" list leaves out `--json scope ...`. It also says exit 2 means argument misuse, but scope exits 2 for git and read failures too. | plugins/autopilot/README.md:419 | BOB |
| R22 | [1/3] | ⚪ | `source-map.json` and the 00018 successor receipt label `scope.py` as an AP00018 asset (`delivery_prd: "00018"`), although AP00085 delivered it. | docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json:10 | BOB |
| R23 | [1/3] | ⚪ | `add` and `remove` rewrite the file without the comments that an external writer such as Runway put there. | plugins/autopilot/controller/autopilot_state/scope.py:75 | BOB |
| R24 | [1/3] | ⚪ | Current loops still select through the frozen `autopilot select`, so they ignore the scope until cutover. | plugins/autopilot/skills/run-autopilot/references/phase-build.md:174 | BOB |

## Consolidation corrections and dispositions

The source consolidator ran successfully but made semantic false merges and
missed paraphrases. Its output and warnings are retained as mechanical-consolidation.md
and mechanical-consolidation.stderr. Model-side corrections preserve all 41
source issue lines across 24 distinct rows. Blake's compound isolation/symbol
line supports both R6 and R7; unrelated issues are not conflated. Alice's
prefix fragment was separated by one newline in alice-normalized.txt for the
mechanical parser; immutable output and receipt are unchanged.

Seven bounded findings have multiple independent voices and enter Tail sweep.
R11 enters the verification queue. Every other row is discarded with concrete
contract evidence or the mandated single-voice rule. Full dispositions are
in the sibling settled-decisions ledger. No Critical or High finding remains.
The cap stays 2 and cycle stays 1. No repair ran in this review session.

- R1: Confirmed in a temporary Git repository: dangling symlink returns None. Sweep regression and fail-closed fix.
- R2: Confirmed in a temporary Git repository: lone CR activates a commented name. Sweep regression and physical-LF parsing.
- R3: Three reviewers identify duplicated grammar and confusing diagnostics. Consolidated compound finding retains all quoted concerns; sweep one shared validation path with tests.
- R4: Three reviewers identify unreleased build history in Fixed. Sweep into Added while retaining user-visible behavior.
- R5: Verified repeated helpers and constants in both test modules. Sweep minimal shared helpers while preserving exact collection and existing fixtures.
- R6: PRD explicitly names this test symbol. Sweep exact rename and preserve regression assertions.
- R7: Verified only one linked worktree is created. Sweep a second real linked worktree assertion as the PRD requires.
- R8: Discard: PRD explicitly names select_eligible as the integration point and leaves host wiring to 00016. The reviewed design preserves the payload reducer. No new protocol operation is authorized. Legacy cutover risk is already documented in the PRD.
- R9: Discard: reviewed design Interfaces & contracts explicitly requires a missing scope remove to write an empty scope. Correct contract behavior, covered by tests.
- R10: Discard: atomic replace is required; durability fsync, writer locking and mode preservation are not. Same-operator 0600 is valid. Bob explicitly categorizes concurrency as KNOWN. No scope expansion.
- R11: Route to verification: coordinator ran python3 scripts/validate.py successfully this cycle, and the queued exact command will run during the mandatory sweep work verification.
- R12: Discard: single-voice Medium. Cleanup code exists; this is optional extra test coverage under the source single-voice rule.
- R13: Discard: single-voice Low. Test-environment hardening is not part of the pinned scope acceptance scenarios.
- R14: Discard: single-voice Low. Reader/writer rewrite contract is explicit; optional README detail does not block the feature.
- R15: Discard: single-voice Medium and specified message is verbatim PRD contract. README supplies the complete runnable controller command. Changing the hint would violate that contract.
- R16: Discard: reviewed design explicitly adds --project-root and retains --json. B7 fail is retained raw, not rewritten.
- R17: Discard: pure filter has no root parameter; reviewed design requires lifecycle to attach the exact refusal message. Current code follows it.
- R18: Discard: fail-closed Git inspection is explicit in the reviewed contract. Per-worktree scope requires a Git checkout.
- R19: Discard: operator expressly allows current delivery-pin reconciliation with byte-exact archived historical receipts. Historical observations remain unchanged and no new host certification is claimed.
- R20: Discard: __all__ was required by the existing style/export-hygiene gate during build. Removing it reopens an established gate, with no correctness gain.
- R21: Discard: single-voice Low. Dedicated scope section already gives complete commands and errors; main list completeness is optional polish.
- R22: Discard: unchanged generator compatibility labels are documented separately from AP00085 delivery identity. Operator authorized this reconciliation and prohibits generator changes.
- R23: Discard: sorted rewrite with one name per line is the explicit writer contract. Retaining comments would change that contract.
- R24: Discard: PRD Risks explicitly accepts legacy-host behavior until controller cutover. Frozen source stays read-only; host wiring belongs to 00016.

## Alice

Anthropic (Kiro, claude-opus-5.5, xhigh).

Now the product diff.[ALICE] 🟡 A scope file that is a dangling symlink reads as an absent scope. `path.read_text` raises `FileNotFoundError` for a symlink whose target is missing, and `read_scope` returns `None`. The main checkout then runs unscoped selection, and `scope show` prints `"scope": null`. Symlinked scope files are a supported case (see `test_scope_file_path_keeps_symlink_at_git_path`), and the design says unreadable files must fail closed. Fix: on `FileNotFoundError`, raise `ScopeError` when `path.is_symlink()` is true, and add a test for it | File: plugins/autopilot/controller/autopilot_state/scope.py:56 | Task: 1
[ALICE] 🟡 The `prd.enter` reducer ignores the scope. It picks with `select(_present(wip, candidates), _present(backlog, candidates))` from a list the caller supplies. `select_eligible` is not a protocol operation or a CLI command, so a host that runs out of process cannot reach the scoped selection. Such a host must carry its own selection rule, which defeats the PRD success metric and the exit criterion "a loop in a scoped worktree can only pick a scoped PRD". Fix: apply `filter_candidates` (and the refusal) in `enter`, or record this gap durably against host wiring PRD 00016 | File: plugins/autopilot/controller/autopilot_state/lifecycle.py:439 | Task: general
[ALICE] 🟡 main.py repeats the scope grammar regex inline (`re.fullmatch(r"[0-9]{5}-[A-Za-z0-9_.-]+\.md", ...)`), so it can drift from `scope._PRD_NAME`. Its error, "invalid PRD file name", does not name the rejected basename. Separately, the `write_scope` error says "autopilot scope file <path> is not a PRD file name", which blames the file instead of the name. Fix: expose one validator in scope.py that raises a message naming the bad basename, call it for add and remove, and drop `import re` | File: plugins/autopilot/controller/main.py:54 | Task: 3
[ALICE] 🟡 No test covers the temp-file cleanup when a write fails. `test_scope_file_write_failure_preserves_existing_scope` checks only the old bytes. `selection_tree` skips `.git/`, so a leftover `.git/.autopilot-scope-*` file goes unseen, and removing the `finally: unlink` would not fail any test. Fix: assert that `path.parent.glob(".autopilot-scope-*")` is empty after the forced `os.replace` failure | File: tests/autopilot/test_controller_scope.py:209 | Task: 1
[ALICE] 🟡 CHANGELOG files three entries for the unreleased scope feature under "Fixed". These are the explicit-root/cwd entry, the "Apply each checkout's PRD scope…" entry and the physical-newline/symlink entry. Users will read them as fixes to released behavior. The second entry also repeats the Added "per-worktree PRD scope files…" entry. Fix: fold all three into the two Added bullets | File: plugins/autopilot/CHANGELOG.md:11 | Task: 4
[ALICE] 🟡 The test helpers `git` and `selection_tree` are defined twice, in scope_command_cases.py and in test_controller_scope.py (lines 20 and 351). scope_command_cases.py also relies on fixtures and on a `sys.path` insert that test_controller_scope.py sets up before it imports the module at the bottom. Fix: move the shared helpers and the `project`/`linked_project` fixtures to tests/autopilot/conftest.py, and keep the re-export only for `-k command` collection | File: tests/autopilot/scope_command_cases.py:19 | Task: 3
[ALICE] ⚪ `read_text` uses universal newlines, so a lone `\r` becomes a line break. A line like `# c\r00002-x.md` then yields an entry, and later line numbers shift. This conflicts with the "physical newline" rule that the `split("\n")` and the \u2028/\f tests protect. Fix: read with `newline=""` or use `read_bytes().decode("utf-8")` | File: plugins/autopilot/controller/autopilot_state/scope.py:56 | Task: 1
[ALICE] ⚪ The tests that expect git inspection to fail assume `tmp_path` is not inside any git repository. If TMPDIR sits under a repository, git finds the parent repo and the tests break. Fix: set `GIT_CEILING_DIRECTORIES` to `tmp_path.parent` with monkeypatch | File: tests/autopilot/test_controller_scope.py:147 | Task: 1
[ALICE] ⚪ The README does not say that `scope add` and `scope remove` rewrite the file as sorted names only. Comments that Runway or another tool wrote are dropped on the first command write | File: plugins/autopilot/README.md:475 | Task: 4
[ALICE] ⚪ The PRD names the test `test_scope_file_invalid_line_errors`, but it exists only as `test_scope_file_invalid_line_errors_name_path_and_physical_line`. The `-k` filter still matches, but the PRD's named-symbol list does not | File: tests/autopilot/test_controller_scope.py:109 | Task: 1

R1: fail
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: fail
R11: pass
R12: pass
R13: pass

## Blake

Anthropic (Kiro, claude-opus-5.5, xhigh).

[BLAKE] 🟡 The `prd.enter` reducer still picks wip-first and lowest number from a candidate list that the caller supplies, and it never checks the scope. A host that sends a raw `wip/` listing gets the exact defect this PRD fixes: an out-of-scope PRD runs, and an unscoped linked worktree with two `wip/` PRDs picks the lowest instead of refusing. The controller CLI also exposes no operation that reaches `select_eligible`. So the success metric "every loop gets the scope through the controller's selection operation" holds only by caller convention. | File: plugins/autopilot/controller/autopilot_state/lifecycle.py:439 | Task: general
[BLAKE] 🟡 Running `scope remove` when no scope file exists creates an empty scope file. That silently changes an unscoped checkout to "nothing to run": the main checkout drains everything, and a linked worktree drains its sole `wip/` PRD. The spec says only `add` creates the file and that `remove` "keeps" a file that becomes empty. A test locks this behavior in (`test_scope_command_remove_absent_scope_creates_deliberate_empty_scope`). | File: plugins/autopilot/controller/main.py:57 | Task: Phase 1 task 2
[BLAKE] 🟡 The refusal message tells the user to run `autopilot scope add <basename>`, but no `autopilot` executable exists (there is no `plugins/autopilot/bin`). The real command is `python3 <root>/controller/main.py --json scope add`, and it fails without `--json`. The fix hint that the Risks section relies on cannot be run as printed. The PRD dictates the message text, so this is partly a PRD gap. | File: plugins/autopilot/controller/autopilot_state/lifecycle.py:267 | Task: general
[BLAKE] ⚪ Each scope subcommand adds a `--project-root` option that the spec does not list (the spec says "run in the project root"). The CHANGELOG also records this option under Fixed. | File: plugins/autopilot/controller/main.py:43 | Task: Phase 1 task 2
[BLAKE] ⚪ When `add` or `remove` gets an invalid name, the CLI prints the generic "invalid PRD file name" without naming the bad basename. The CLI also duplicates the name regex instead of reusing `scope._PRD_NAME`, so the two copies can drift apart. | File: plugins/autopilot/controller/main.py:54 | Task: Phase 1 task 2
[BLAKE] ⚪ `filter_candidates`, which is an export, raises `ScopeRefusal` with a non-spec message ("unscoped linked worktree has multiple WIP PRDs"). Only the `select_eligible` wrapper produces the specified message, so a direct caller gets different text. | File: plugins/autopilot/controller/autopilot_state/scope.py:110 | Task: Phase 0
[BLAKE] ⚪ The `write_scope` validation error says "autopilot scope file <path> is not a PRD file name", which wrongly calls the file itself the bad name. | File: plugins/autopilot/controller/autopilot_state/scope.py:81 | Task: Phase 0
[BLAKE] ⚪ `write_scope` has three weak points. It does not fsync before `os.replace`, so a crash can leave an empty scope (this fails closed, to drained). `add` and `remove` run read-modify-write with no lock, so a concurrent Runway write can be lost. The temp file is created mode 0600, which replaces the old file's mode. | File: plugins/autopilot/controller/autopilot_state/scope.py:92 | Task: Phase 0
[BLAKE] ⚪ `select_eligible` now raises `ScopeError` in a project root that is not a git repository, where PRD 00019 selection used to work. The README documents this fail-closed change, but the spec does not mention it. | File: plugins/autopilot/controller/autopilot_state/lifecycle.py:259 | Task: Phase 1 task 1
[BLAKE] ⚪ The isolation test never creates a second linked worktree, although the spec scenario requires that a second worktree not see the scope. The spec symbol `test_scope_file_invalid_line_errors` exists only under a longer name, and the test does not use the literal `../x.md` fixture. | File: tests/autopilot/test_controller_scope.py:46 | Task: Phase 0
[BLAKE] ⚪ The CHANGELOG lists the unreleased scope feature under Fixed (three entries) as well as Added, so new work appears as bug fixes. | File: plugins/autopilot/CHANGELOG.md:11 | Task: Phase 2 task 1
[BLAKE] ⚪ The 00014 host receipt was rewritten in place: its delivery identity is now AP00085 and it has a new `package_revision`. The spec says "without changing historical receipts". An archived copy sits in `00085-build/historical/`, but the live file is still changed. | File: docs/dev/project-management/autopilot/reports/00014-v2-host-delivery-receipts.json:9 | Task: Phase 2 task 2
[BLAKE] ⚪ I could not verify the Phase 2 exit criterion `python3 scripts/validate.py` because shell use is prohibited. I found no record that it ran. | File: N/A | Task: Phase 2

B1: pass
B2: pass
B3: pass
B4: pass
B5: pass
B6: pass
B7: fail
B8: pass
B9: pass
B10: pass
B11: pass
B12: pass
B13: pass
B14: pass
B15: pass
B16: pass
B17: pass
B18: pass
B19: pass

## Bob

Anthropic (Kiro, claude-opus-5.5, xhigh).

[BOB] 🟡 The CLI copies the v1 name grammar as an inline regex (`main.py:54`) instead of reusing `scope._PRD_NAME` (`scope.py:12`). A later grammar change could make CLI validation disagree with the reader and writer. | File: plugins/autopilot/controller/main.py:54 | Task: 3
[BOB] ⚪ The CLI's invalid-name error, "invalid PRD file name", does not name the rejected entry. `read_scope` and `write_scope` both name it. | File: plugins/autopilot/controller/main.py:55 | Task: 3
[BOB] 🟡 `read_scope` uses `Path.read_text`, which turns a lone `\r` into a newline. `# note\r00002-x.md` then activates `00002-x.md` and shifts error line numbers. This contradicts the CHANGELOG claim "tied to physical newlines" and differs from readers of the public format that split only on LF. | File: plugins/autopilot/controller/autopilot_state/scope.py:56 | Task: 1
[BOB] 🟡 `git`, `selection_tree`, `ROOT` and `CONTROLLER` are byte-identical copies in both test modules. | File: tests/autopilot/test_controller_scope.py:20 | Task: general
[BOB] ⚪ The `__all__` list repeats the 10 imported command-test names. No linter in this repo needs it, and pytest collects imported tests without it. | File: tests/autopilot/test_controller_scope.py:665 | Task: 3
[BOB] 🟡 Three `Fixed` entries (explicit root with no cwd, physical newlines, symlink replacement) describe build iterations of the unreleased scope feature. They also overlap the two `Added` entries. | File: plugins/autopilot/CHANGELOG.md:11 | Task: 4
[BOB] ⚪ The `write_scope` invalid-name message reads "autopilot scope file <path> is not a PRD file name", which says the file is not a PRD name. | File: plugins/autopilot/controller/autopilot_state/scope.py:81 | Task: 1
[BOB] ⚪ The README "Runtime and commands" list leaves out `--json scope ...`. It also says exit 2 means argument misuse, but scope exits 2 for git and read failures too. | File: plugins/autopilot/README.md:419 | Task: 4
[BOB] ⚪ The PRD's new symbol `test_scope_file_invalid_line_errors` exists only as `test_scope_file_invalid_line_errors_name_path_and_physical_line`. `-k` still matches it. | File: tests/autopilot/test_controller_scope.py:109 | Task: 1
[BOB] ⚪ A dangling symlink at the scope path raises FileNotFoundError and reads as absent. Selection then runs unscoped (all PRDs in the main checkout), although the tests treat symlinked scope files as supported. | File: plugins/autopilot/controller/autopilot_state/scope.py:57 | Task: 1
[BOB] 🟡 The PRD isolation scenario says a scope must not be seen by the main checkout "or a second worktree". The test creates only one linked worktree, so linked-to-linked isolation is not pinned. | File: tests/autopilot/test_controller_scope.py:46 | Task: 1
[BOB] ⚪ Cannot statically verify: `python3 scripts/validate.py` passes after the last task (PRD exit criterion). No run is recorded in the 00085-build reports. | File: N/A | Task: general
[BOB] ⚪ `prd.enter` does not apply the scope. A caller-supplied `prds` list can still enter an out-of-scope wip PRD, and `select_eligible` has no CLI or protocol entry point. | File: plugins/autopilot/controller/autopilot_state/lifecycle.py:416 | Task: 2
[BOB] ⚪ `source-map.json` and the 00018 successor receipt label `scope.py` as an AP00018 asset (`delivery_prd: "00018"`), although AP00085 delivered it. | File: docs/dev/project-management/autopilot/reports/00018-v2-controller-delivery-receipts.json:10 | Task: 5
[BOB] ⚪ `scope remove` on an absent file writes an empty scope. In an unscoped main checkout this changes "select all" to "select nothing". | File: plugins/autopilot/controller/main.py:57 | Task: 3
[BOB] ⚪ `add` and `remove` rewrite the file without the comments that an external writer such as Runway put there. | File: plugins/autopilot/controller/autopilot_state/scope.py:75 | Task: 3
[BOB] ⚪ Two concurrent `scope add` or `scope remove` runs can lose an update (read-modify-write with no lock). | File: plugins/autopilot/controller/main.py:51 | Task: 3
[BOB] ⚪ Current loops still select through the frozen `autopilot select`, so they ignore the scope until cutover. | File: plugins/autopilot/skills/run-autopilot/references/phase-build.md:174 | Task: general

FIX:
- CLI duplicates the grammar regex — plugins/autopilot/controller/main.py:54 — validate with `scope._PRD_NAME.fullmatch(name)` (or rename it to a public `PRD_NAME`) and remove `import re` at main.py:4.
- CLI error does not name the bad entry — plugins/autopilot/controller/main.py:55 — raise `ScopeError(f"not a PRD file name: {name}")` for the first invalid requested name.
- Lone CR is treated as a line break — plugins/autopilot/controller/autopilot_state/scope.py:56 — use `content = path.read_bytes().decode("utf-8")` (strip still removes the CR of CRLF), and add a `"\r"` case to test_scope_file_comment_ends_only_at_physical_newline (tests/autopilot/test_controller_scope.py:279).
- Duplicated test helpers — tests/autopilot/test_controller_scope.py:20 — define `git`, `selection_tree`, `ROOT` and `CONTROLLER` once (scope_command_cases.py or a new tests/autopilot/conftest.py) and import them. Remove the copies at test_controller_scope.py:13,14,20,351.
- `__all__` is noise — tests/autopilot/test_controller_scope.py:665 — delete the `__all__` list. The import alone gets the tests collected.
- CHANGELOG fixes for unreleased work — plugins/autopilot/CHANGELOG.md:11 — fold lines 11 and 13 into the Added entries at lines 18-19. Keep at most the line 12 entry under Fixed, as the wrong-PRD-pick fix.
- Misleading writer message — plugins/autopilot/controller/autopilot_state/scope.py:81 — change it to `f"autopilot scope entry for {path} is not a PRD file name: {name}"`.
- README commands and exit codes — plugins/autopilot/README.md:419 — add `--json scope show|add|remove [--project-root PATH] [NAME...]` to the list. Say at line 425 that scope also exits 2 on git or scope-file errors.
- PRD-named test symbol missing — tests/autopilot/test_controller_scope.py:109 — rename the test to `test_scope_file_invalid_line_errors`.
- Dangling symlink reads as absent scope — plugins/autopilot/controller/autopilot_state/scope.py:57 — in the FileNotFoundError branch, raise `ScopeError` when `path.is_symlink()`. Add a test for it.
- Second-worktree isolation not tested — tests/autopilot/test_controller_scope.py:46 — add a second `git worktree add`. After the first linked worktree writes its scope, assert `read_scope(second) is None` and that the two scope paths differ.
VERIFY:
- validate.py exit criterion — run `python3 scripts/validate.py` from the repository root at 15cefa9858c7c6f7fcb59dec68a2a0007c5d41c1 and confirm exit 0.
KNOWN:
- `prd.enter` does not apply the scope — design 00019 keeps `prd.enter` a pure function of its payload, fed from `select_eligible`. PRD 00085 names `select_eligible` as its only integration point and leaves host wiring to PRD 00016.
- Source map and receipt label `scope.py` as 00018 — the PRD requires the generator to stay unedited ("Run, not edited"). The receipt's `schema_compatibility` field and task-5-retry-validation.md say the real delivery identity is AP00085.
- `remove` on an absent file writes an empty scope — the plan's design note chose this ("A missing scope remove writes an empty scope"), and the JSON output shows `"scope": []`.
- Rewrites drop external comments — the PRD contract requires a sorted rewrite with one name per line.
- Concurrent updates can be lost — the PRD requires only an atomic replace, not locking. A lock would be a new feature.
- Legacy loops ignore the scope — the PRD Risks section accepts this. claude-autopilot is frozen, and the scope takes effect at cutover to the controller.

R1: pass
R2: pass
R3: pass
R4: pass
R6: pass
R7: pass
R8: pass
R9: pass
R10: pass
R11: pass
R12: pass
R13: pass

```
D1: pass
D2: pass
D3: pass
D4: pass
D5: pass
```

Verdict: 24 findings
Tests: 2460 passed, 0 failed, 0 skipped (suite run this cycle)

# AP00085 implementation model audit

The sibling JSON binds the current PRD, cycle, work_start_sha and every attempt
to 19 copied raw native dispatch metadata rows. Its fingerprint is
`88f996cb55baf95bea1ae76c79d6710ce94db0638fc9ae5d0439355a9f44d303`.
The host driver validated all evidence hashes, task coverage and provider
mapping. It requires the independent Anthropic Alice, Blake and Bob roster.
No completion reviewer has run in this build session.

| Task | Retained implementation contributions | Correlation |
| --- | --- | --- |
| 1 | gpt-6.1-sol/high; gpt-6-astra/high | Tess initial, strengthen and regression; Ivan initial and bounded repair; committed cleanup. Two truthful implementation attempts, detailed in 00085-build/task-1.md. |
| 2 | gpt-6.1-sol/high | Prior committed Tess initial/quality work, attended strengthen, selection implementation. The prior aborted infrastructure attempt remains unchanged. Test commits dbbfb96 and 88ca155; implementation a40fbe5. |
| 3 | gpt-6.1-sol/high; gpt-6-astra/high | Tess initial, strengthen, export hygiene and fail-first cwd regression; initial implementation 472f79d and bounded repair 4c5e8d1. Initial and repair have separate actual-model attempt rows. |
| 4 | gpt-6.1-sol/medium | Documentation implementation e3aea5d. |
| 5 | gpt-6.1-sol/medium | Initial refresh and same-tier feedback retry, including portable README correction d5177a1, metadata refresh and exact current-byte gates. Failed intermediate maps and gates remain in evidence. |

For each contribution, `00085-build/dispatch-models.jsonl` records task, agent,
dispatch/session correlation, original native log path and line, copied path
and line, provider, model, effort and line SHA256. Each copied metadata file
contains the original session_meta line and first turn_context line unchanged.
The former proves native agent identity and provider; the latter names the
observed model and effort. The audit cites that exact second line, hashing
its bytes without its newline. Per-task reports connect commits, dispatch IDs,
failure triggers, test gates and repairs to those native sessions.

Planning, coordinator-only work, Devon's restored temporary mutations and
read-only Pat reviews are excluded. Task 5 cleanup is also excluded because
it found no slop and changed nothing; its raw metadata is retained separately.
Task 1 cleanup contributed a commit and is included. The launcher label
`codex` is retained separately from actual model origin. No reviewer model,
prompt example, tier alias, auto route or coordinator model is used to infer
an implementor. Every observed contributor is OpenAI; external Sonnet reviews
are review evidence only.

Fresh review entry initialized cycle 1 and regenerated the snapshot fingerprint.
All 19 evidence line hashes were rechecked against raw metadata and correlated
with dispatch-models.jsonl and all five task reports. Attempt provenance is
unchanged. Run review-route before dispatch. This audit is not a review receipt.
The full three-lens provider roster and fresh-session boundary remain required.

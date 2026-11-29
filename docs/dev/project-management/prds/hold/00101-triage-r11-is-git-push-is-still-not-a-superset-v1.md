---
catchup: skip
design: skip
ledger: deferred/202611282319-deferred.json
ledger_key: b76d4f6e6447
source_prd: 00014-autopilot-host-execution-v2.md
severity: high
---

# Triage: [R11] is_git_push is still not a superset of the source grammar (prior R16 pa...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611282319`, ledger `deferred/202611282319-deferred.json`, type `cap-overflow`, cycle `3`, consensus `1/5`, op_id `990968dc58b8-dd9`, raised against `00014-autopilot-host-execution-v2.md`.

Issue: [R11] is_git_push is still not a superset of the source grammar (prior R16 partly open): it matches the whole word push instead of a substring of the quote-stripped segment, does not drop redirections before unwrapping, and tests '$(' after bracket stripping has already removed every '('. Ten commands the source reports push-like return False at HEAD. Introduced by this cycle's own rework (commit ed59915).

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `b76d4f6e6447`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `b76d4f6e6447` from `00014-autopilot-host-execution-v2.md` until a human triages it
- **Exports**: none

### Dependencies
- triage: No dependencies (foundation)

## Tasks

### Phase 0: Foundation
- [ ] triage: promote to backlog or close - Acceptance: this file is no longer under docs/dev/project-management/prds/hold/

### Phase 1: Core
No implementation tasks until attended triage.

## Success Criteria

- This file is no longer under `docs/dev/project-management/prds/hold/`.

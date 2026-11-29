---
catchup: skip
design: skip
ledger: deferred/202611291453-deferred.json
ledger_key: ff983d671849
source_prd: 00014-autopilot-host-execution-v2.md
severity: 🟠
---

# Triage: Duty coverage says "intercepted" for Claude (all nine duties) and Codex (seve...

## Problem

Deferred finding with no PRD owner when this stub was minted: batch `202611291453`, ledger `deferred/202611291453-deferred.json`, type `deferred_decision`, cycle `1`, raised against `00014-autopilot-host-execution-v2.md`.

Issue: Duty coverage says "intercepted" for Claude (all nine duties) and Codex (seven). It is derived from HOOK_REGISTRATIONS, not observed. The bundles also say `activated: false`, and plugin.json has no hooks field. `host_duty_coverage` uses these strings to unblock implementor roles. The PRD says to retain Claude hooks through supported packaging and prove interception. Nothing shipped registers the hooks, and no real run proved interception.

## Solution

Attended triage. A human promotes this finding into a backlog PRD through normal PRD authoring and review, or closes it. Autopilot never drains `docs/dev/project-management/prds/hold/`, and this stub is never auto-promoted.

## Requirements

### Must have
- A triage decision for ledger key `ff983d671849`: a backlog PRD, or closed.

### Nice to have
- None until triage.

## Implementation

### Module: triage
- **Location**: `docs/dev/project-management/prds/hold/`
- **Responsibility**: hold ledger key `ff983d671849` from `00014-autopilot-host-execution-v2.md` until a human triages it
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

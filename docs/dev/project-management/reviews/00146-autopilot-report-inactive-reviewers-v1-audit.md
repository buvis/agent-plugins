# Decision Audit Log: 00146-autopilot-report-inactive-reviewers-v1

PRD: `00146-autopilot-report-inactive-reviewers-v1.md`
Started: 2026-12-27T09:37:58Z
Completed: 2026-12-27T09:37:58Z
Autonomous: 2  |  Deferred: 1  |  Doubts: 0

### [autonomous] 2026-12-27T09:37:58Z

**Decision**: The regression test does not pin the second half of Must-have 3 (active timeout, exhausted retry, substitute, still-lost dispatched reviewer). Its Carl check is met by the first sentence alone, so deleting those sentences from either document leaves the test green.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [autonomous] 2026-12-27T09:37:58Z

**Decision**: The dispatch-rows assertion only requires a non-empty block with no eve row. A generic persona row, a missing bob or carl row, or invented alice or blake rows still pass.

**Choice**: auto-fixed

**Rationale**: fixed by review-close

### [deferred] 2026-12-27T09:37:58Z

**Decision**: The provenance test file is over the 800-line limit. It was over before this change (848 lines, 851 now).

**Choice**: deferred

**Rationale**: deferred by review-close

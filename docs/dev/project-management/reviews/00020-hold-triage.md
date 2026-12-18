# Triage of PRD 00020 hold findings

Batch `202611301243`. The table uses the original hold numbers. The destination PRDs retain the ledger keys so another done gate recognizes their owners.

The policy and fixture closeout uses 00145. Master already uses 00119 and 00122 for different PRDs and reserves 00120 and 00121 in intake.

| Hold ID | Ledger key | Finding | Decision and owner |
|---|---|---|---|
| 00119 | `701731eb2ffc` | Solo policy digest | Closed in [00145](../prds/done/00145-triage-prd-00020-policy-and-fixture-failures-v1.md) |
| 00120 | `464d31a31a1e` | Red exit gate | Closed in [00145](../prds/done/00145-triage-prd-00020-policy-and-fixture-failures-v1.md) |
| 00121 | `9b3677d9fb95` | Transition fixture failures | Closed in [00145](../prds/done/00145-triage-prd-00020-policy-and-fixture-failures-v1.md) |
| 00122 | `4d86491b9bf0` | Critical stall custody | Promoted to [00116](../prds/backlog/00116-autopilot-controller-custody-discharge-v1.md); commit `2f7be55c` fixed last-close proof. The owner covers the remaining ordinary-site stall and re-entry. |
| 00123 | `037910c9ba0a` | Critical park custody | Promoted to [00116](../prds/backlog/00116-autopilot-controller-custody-discharge-v1.md) |
| 00124 | `e4fc9cf69b5c` | Exit reset | Promoted to [00124](../prds/backlog/00124-autopilot-reset-review-on-prd-exit-v1.md) |
| 00125 | `f49d71e9d01a` | Custody admission and verification waiver | Promoted to [00124](../prds/backlog/00124-autopilot-reset-review-on-prd-exit-v1.md) and [00116](../prds/backlog/00116-autopilot-controller-custody-discharge-v1.md) for custody admission. |
| 00126 | `fba03a5850d6` | Solo escalation state | Promoted to [00126](../prds/backlog/00126-autopilot-recover-review-rounds-v1.md) |
| 00127 | `c9643bd32a69` | Freeze before handoff | Promoted to [00126](../prds/backlog/00126-autopilot-recover-review-rounds-v1.md) |
| 00128 | `d9d1c6fbb661` | Revoked acceptance | Promoted to [00126](../prds/backlog/00126-autopilot-recover-review-rounds-v1.md) |
| 00129 | `58da15b03c4c` | Build session history | Promoted to [00129](../prds/backlog/00129-autopilot-retain-review-session-identities-v1.md) |
| 00130 | `bc79460c3004` | Unsuccessful exit identity | Promoted to [00129](../prds/backlog/00129-autopilot-retain-review-session-identities-v1.md) |
| 00131 | `3f69767d9d4a` | Retry and state headroom | Promoted to [00132](../prds/backlog/00132-autopilot-reserve-review-capacity-v1.md) |
| 00132 | `effa864af30e` | Close read budget | Promoted to [00132](../prds/backlog/00132-autopilot-reserve-review-capacity-v1.md) |
| 00133 | `00a545d53b49` | Log proof and summary bounds | Promoted to [00133](../prds/backlog/00133-autopilot-bind-verification-to-review-v1.md) |
| 00134 | `7d558e31ddee` | Verification retention | Promoted to [00133](../prds/backlog/00133-autopilot-bind-verification-to-review-v1.md) |
| 00135 | `044a929616f4` | Observed head and tree | Promoted to [00133](../prds/backlog/00133-autopilot-bind-verification-to-review-v1.md) |
| 00136 | `88911c74774b` | Evidence store containment | Promoted to [00136](../prds/backlog/00136-autopilot-confine-review-evidence-v1.md) |
| 00137 | `0f1da77ad0d4` | Final symlink target | Promoted to [00136](../prds/backlog/00136-autopilot-confine-review-evidence-v1.md) |
| 00138 | `d9f7e281c749` | Legacy bind and wire refusals | Promoted to [00139](../prds/backlog/00139-autopilot-validate-controller-wire-results-v1.md) for typed refusal. Legacy adoption stays in [00114](../prds/backlog/00114-autopilot-controller-review-recovery-v1.md). |
| 00139 | `7cba95c5762f` | Runtime result union | Promoted to [00139](../prds/backlog/00139-autopilot-validate-controller-wire-results-v1.md) |
| 00140 | `c03e3dcb90e4` | Helper origin and error mapping | Promoted to [00136](../prds/backlog/00136-autopilot-confine-review-evidence-v1.md) |
| 00141 | `cd78ecaf56af` | Lifecycle and integration fixtures | Closed in [00145](../prds/done/00145-triage-prd-00020-policy-and-fixture-failures-v1.md) |
| 00142 | `fe83d3e80bda` | Critical exit at ordinary stall site | Promoted to [00116](../prds/backlog/00116-autopilot-controller-custody-discharge-v1.md) |
| 00143 | `605227c4669b` | Public error enum | Promoted to [00139](../prds/backlog/00139-autopilot-validate-controller-wire-results-v1.md) |

# Assumptions ledger (batch 202611282319, PRD 00014 v2 readmission)

> Tasks 1 and 2 are post-hoc records of the attended recovery (ac421b8, aa7814e, f578bbd); no implementor dispatch ran for them in this plan, so they carry no `ASSUMPTIONS:` lines. The previous ledger (batch 202611242306, PRD 00019) is in git history.

## 3: [R3] Archive the prior v2 review cycle files and verify the sealed recovery at final HEAD

- Ivan placed the new capsule sentence directly after the sentence that holds the changed review-3 reference. The task said only "there".
- Ivan ran the validator by its absolute path. Bash does not keep the working directory, and the script does not depend on it.
- MOVED.md uses repository-relative paths in the table, from `docs/dev/project-management/` down.

# Assumptions ledger (batch 202612191034, PRD 00146)

## 1: Add the inactive-reviewer procedure regression test

- Tess: the rule and the Carl paragraph must be prose, not inside a fenced example or HTML comment.
- Tess: the Carl statement fits in one paragraph with the words "disabled", "batch" and "reason".
- Tess: the `reviewers:` line is in the frontmatter of the format example, in the order alice, blake, bob, carl.
- Tess: timeout, retry, substitute and lost outcomes get no extra asserts.

## 2: Write inactive optional reviewers as disabled

- Ivan: the example `dispatch_rows` shows only bob and carl, because rows open only for CLI reviewers.
- Pat (LOW, not changed): the rule is repeated in SKILL.md step 8 and output-formats.md.
- Pat (LOW, not changed): the "identified as lost" sentence names no mechanism.
- Served models: Tess and Ivan claude-sonnet-5-6, Pat claude-sonnet-5-5.

## 3: Refresh the delivery receipt and source map

- A script that uses the repo's map writer may move `destination_line` values; this is neither a hand edit nor a load into model context.

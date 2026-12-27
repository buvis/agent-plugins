# Record the source's model change in the port drift ledger

Status: processed, specced as PRD 00153. Recorded 2026-12-24.

Source: follow-up of the session of 2026-12-24 that moved `autoclaude` to the current Claude models.

## Idea

The frozen source `buvis/claude-autopilot` got one commit after the port's pin, with a freeze exception from the user: `767a7cbc`. It moves the pinned models of the phase sessions from Opus 5 and Sonnet 5 to Opus 5.6 and Sonnet 5.6. It also makes the default fallback model read the routed Sonnet constant instead of a second copy of the ID.

The port does not know this commit. The drift ledger still calls `7e17947b` the final source commit, and four ported texts still name Opus 5 or Sonnet 5.

# Requirements: Retry uploads

Sources: .kiro/specflow/intake/processed/00001-retry-uploads/

## Purpose

Retry a failed upload to the archive server.

## Requirements

### REQ-001: Retry uploads

Source: the idea

**User story:** As a user, I want this change, so that retry a failed upload to the archive server.

#### Acceptance criteria

1. WHEN an upload fails with a timeout THE SYSTEM SHALL try it again with a growing wait, making at most three attempts in total.
2. WHEN the server answers THE SYSTEM SHALL parse the ISO 8601 `stored_at` field of the JSON answer and return it in the upload result.
3. IF the answer has no valid `stored_at` field THEN THE SYSTEM SHALL raise `ValueError` and make no further attempt.

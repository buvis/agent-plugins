"""Payload shape checks for the controller's saga and reducer operations."""

from __future__ import annotations

from . import schema


def _bounded_text(value: object, limit: int) -> None:
    if not isinstance(value, str) or not 1 <= len(value.encode("utf-8")) <= limit:
        raise schema.SchemaError(f"Text must contain 1 to {limit} UTF-8 bytes")


def validate_saga_payload(operation: str, payload: dict) -> None:
    if operation == "prd.enter":
        schema._object(payload, {"prds"})
        if not isinstance(payload["prds"], list):
            raise schema.SchemaError("invalid prds")
    elif operation == "phase.handoff":
        schema._object(payload, {"phase", "next_phase", "outcome"})
        if not all(isinstance(value, str) for value in payload.values()):
            raise schema.SchemaError("invalid handoff")
    elif operation in ("prd.stall", "prd.park"):
        schema._object(payload, {"prd", "site", "detail"})
        schema._identity(payload["prd"])
        schema._text(payload["site"])
        schema._text(payload["detail"])
    elif operation == "prd.defer":
        schema._object(payload, {"prd", "record"})
        schema._identity(payload["prd"])
        if not isinstance(payload["record"], dict):
            raise schema.SchemaError("invalid record")


def validate_reducer_payload(operation: str, payload: dict) -> None:
    if operation == "task.replace":
        schema._object(payload, {"tasks", "allow_expansion"})
        if (not isinstance(payload["tasks"], list)
                or not isinstance(payload["allow_expansion"], bool)):
            raise schema.SchemaError("invalid task plan")
        for item in payload["tasks"]:
            schema._task({**schema._object(item, {"id", "subject", "status", "depends_on"}),
                          "attempts": []})
    elif operation == "task.start":
        schema._object(payload, {"id"})
        schema._identity(payload["id"])
    elif operation == "task.finish":
        schema._object(payload, {"id", "outcome"})
        schema._identity(payload["id"])
    elif operation == "task.attempt":
        schema._object(payload, {"id", "implementor", "outcome"})
        schema._identity(payload["id"])
    elif operation == "lane.route":
        schema._object(payload, {"prd_frontmatter"})
        if not isinstance(payload["prd_frontmatter"], dict):
            raise schema.SchemaError("invalid frontmatter")
    elif operation == "policy.bind":
        schema._object(payload, {"lane", "reason"})
        if not isinstance(payload["lane"], str):
            raise schema.SchemaError("invalid lane")
        schema._text(payload["reason"])
    elif operation == "job.plan":
        schema._object(payload, {"jobs"})
        if not isinstance(payload["jobs"], list):
            raise schema.SchemaError("invalid job plan")
        for spec in payload["jobs"]:
            # A caller spec is closed: every key is required and every value
            # checked here, so a malformed spec is an invalid_request and never
            # reaches the state check that validates the committed row.
            schema._job_spec(spec, required=schema.JOB_SPEC_KEYS)
    elif operation == "job.next":
        schema._object(payload, set())
    elif operation == "job.claim":
        schema._object(payload, {"job_id"})
        schema._identity(payload["job_id"])
    elif operation == "job.record_exit":
        _validate_record_exit_payload(payload)
    elif operation in ("review.record_stage", "review.close", "verification.record"):
        _validate_review_or_verification_payload(operation, payload)


def _validate_review_or_verification_payload(operation: str, payload: dict) -> None:
    if operation == "review.record_stage":
        schema._object(payload, {"execution_profile", "allowed_inputs", "builder_session_refs"})
        schema._text(payload["execution_profile"])
        schema._dict(payload["allowed_inputs"])
        schema._list(payload["builder_session_refs"], schema._identity)
    elif operation == "review.close":
        _validate_close_payload(payload)
    else:
        schema._object(payload, {"artifact"})
        artifact = schema._object(payload["artifact"], {"path", "sha256"})
        schema._text(artifact["path"])
        schema._digest(artifact["sha256"])


def _validate_close_payload(payload: dict) -> None:
    schema._object(payload, {"evidence", "rework_group_ids", "rework_tasks",
                             "deferred_finding_ids", "dismissed"})
    schema._dict(payload["evidence"])
    for key in ("rework_group_ids", "deferred_finding_ids"):
        schema._list(payload[key], schema._identity)
    schema._list(payload["rework_tasks"], _validate_rework_task)
    schema._list(payload["dismissed"], _validate_dismissal)


def _validate_rework_task(item: object) -> None:
    task = schema._object(item, {"group_id", "id", "subject"})
    schema._identity(task["group_id"])
    schema._identity(task["id"])
    schema._text(task["subject"])


def _validate_dismissal(item: object) -> None:
    dismissal = schema._object(item, {"finding_id", "reason"})
    schema._identity(dismissal["finding_id"])
    schema._text(dismissal["reason"])


def _validate_record_exit_payload(payload: dict) -> None:
    envelope_fields = schema._fields(payload, {"job_id", "exit_fact"}, {"envelope"})
    schema._identity(envelope_fields["job_id"])
    if "envelope" in envelope_fields and envelope_fields["envelope"] is not None:
        if not isinstance(envelope_fields["envelope"], dict):
            raise schema.SchemaError("invalid envelope")
    fact = schema._fields(envelope_fields["exit_fact"], {"outcome", "native_session_id"},
                          {"provider", "adapter", "reason", "envelope_sha256"})
    schema._text(fact["outcome"])
    if fact["native_session_id"] is not None:
        schema._identity(fact["native_session_id"])
    for key in ("provider", "adapter", "reason"):
        if key in fact and fact[key] is not None:
            _bounded_text(fact[key], 512)
    if fact.get("envelope_sha256") is not None:
        schema._digest(fact["envelope_sha256"])

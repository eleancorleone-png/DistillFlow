# FROZEN UNFINISHED SOURCE: not a tested deliverable. Do not integrate.
"""Offline planning only: python -B nc05_entry_planner.py < request.json.

Reads one bounded metadata request and prints one inert review record.
It cannot register, start, stop, delete or change anything on Windows.
Use without elevated permissions. Never pass paths, commands or secrets.
"""
import base64
from hashlib import sha256
import json
import sys

from nc05_release import LIMIT as DESCRIPTOR_LIMIT
from nc05_release import canonical, digest, require, select, unique

SCHEMA = "q04.windows-entry-plan-request.v1"
READBACK_SCHEMA = "q04.windows-entry-existing-readback.v1"
LIMIT = 24576
NC05 = "nc05-fixed-ordinary-process-v1"
INSPECT = "read_existing_registration_evidence"
PLAN = "prepare_registration_intent"
CATALOG = "review_catalog_candidate"

PROCESS_DOC = "https://learn.microsoft.com/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessasuserw"
TASK_DOC = "https://learn.microsoft.com/windows/win32/taskschd/security-contexts-for-running-tasks"
SERVICE_DOC = "https://learn.microsoft.com/windows/win32/services/service-security-and-access-rights"

TEMPLATES = {
    NC05: ("ordinary_process", PROCESS_DOC, (
        "already_enrolled_distinct_ordinary_execution_identity",
        "restricted_token_and_fixed_inherited_handle_policy",
        "only_the_frozen_nc05_no_compiler_fixture",
        "no_persistent_scheduler_or_service_configuration",
    )),
    "ordinary-process-candidate-v1": ("ordinary_process", PROCESS_DOC, (
        "ordinary_primary_identity_and_verified_effective_rights",
        "exact_reviewed_image_scope_no_generic_commands",
        "no_privilege_grant_or_new_logon_right",
    )),
    "limited-task-candidate-v1": ("limited_task", TASK_DOC, (
        "ordinary_task_principal_checked_at_actual_logon",
        "limited_run_level_reviewed_logon_type_and_trigger_scope",
        "no_existing_task_replace_or_repurpose",
    )),
    "dedicated-service-candidate-v1": ("dedicated_service", SERVICE_DOC, (
        "dedicated_nonprivileged_service_identity_and_own_process",
        "demand_start_only_if_separately_admitted",
        "no_existing_service_change_or_repurpose_no_new_logon_right",
    )),
}

PIN_FIELDS = {
    "attempt_sha256", "host_epoch_sha256", "release_candidate_sha256",
    "identity_scope_sha256", "rights_scope_sha256", "cleanup_scope_sha256",
}
READBACK_KEYS = {
    "schema", "scope", "pins", "registered_object_sha256",
    "source_receipt_sha256", "current_authority_read_sha256",
    "effective_rights_receipt_sha256", "independent_clock_receipt_sha256",
}


def _keys(x, names):
    require(type(x) is dict and set(x) == names)


def _pins(x):
    _keys(x, PIN_FIELDS)
    for f in PIN_FIELDS:
        digest(x[f])


def _descriptor(text, expected):
    require(type(text) is str and 0 < len(text) <= 4 * ((DESCRIPTOR_LIMIT + 2) // 3))
    raw = base64.b64decode(text, validate=True)
    require(base64.b64encode(raw).decode("ascii") == text)
    result = select(raw)
    require(result["descriptor"] == "shape_only")
    require(result["candidate_sha256"] == expected)
    return sha256(raw).hexdigest()


def _existing_readback(x, expected):
    _keys(x, READBACK_KEYS)
    require(x["schema"] == READBACK_SCHEMA and x["scope"] == "one_exact_existing_object_read_only")
    _pins(x["pins"])
    require(x["pins"] == expected)
    for field in READBACK_KEYS - {"schema", "scope", "pins"}:
        digest(x[field])
    return sha256(canonical(x)).hexdigest()


def plan(raw):
    """Return only a held, non-executable review record; never an approval."""
    held = {"disposition": "HOLD_NO_EFFECT", "authority": "NONE",
            "native_effects": 0, "dispatch": False, "retry": False}
    try:
        require(type(raw) is bytes and 0 < len(raw) <= LIMIT)
        x = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        require(type(x) is dict and type(x.get("mode")) is str)
        mode = x["mode"]
        _keys(x, {"schema", "template", "mode"} if mode == CATALOG else
              {"schema", "template", "mode", "pins", "release_descriptor_b64", "existing_readback"})
        require(x["schema"] == SCHEMA and type(x["template"]) is str and x["template"] in TEMPLATES)
        tpl = x["template"]
        mechanism, docs, constraints = TEMPLATES[tpl]
        common = {**held, "template": tpl, "mechanism": mechanism, "microsoft_source": docs,
                  "constraints": constraints,
                  "native_validation": "not_run",
                  "required_scope": (
                      "separate_issuer_executor_observer_custodian_with_actual_effective_rights",
                      "fixed_reviewed_artifact_policy_and_protected_objects",
                      "no_elevation_no_permission_or_configuration_expansion",
                      "separate_current_revocation_and_one_use_check_at_effect",
                      "known_terminal_then_scoped_cleanup_for_new_owned_objects_only",
                      "preserve_unknown_and_do_not_retry",
                  )}
        if mode == CATALOG:
            return {**common, "status": "HOLD_CATALOG_ONLY", "mode": mode}
        require(mode in (PLAN, INSPECT))
        require(tpl == NC05)  # Other mechanisms never enter the NC05 plan.
        _pins(x["pins"])
        raw_digest = _descriptor(x["release_descriptor_b64"], x["pins"]["release_candidate_sha256"])
        record = {**common, "mode": mode, "pins": x["pins"], "descriptor_bytes_sha256": raw_digest,
                  "source_authentication": "not_performed"}
        if mode == PLAN:
            require(x["existing_readback"] is None)
            return {**record, "status": "HOLD_INTENT_REVIEW_ONLY",
                    "proposed_scope": "one_new_exact_nc05_intent_no_mutation",
                    "must_reconcile_existing_or_unknown_attempt_before_any_effect": True}
        readback_digest = _existing_readback(x["existing_readback"], x["pins"])
        return {**record, "status": "HOLD_EXISTING_READBACK_REVIEW_ONLY",
                "readback_metadata_sha256": readback_digest,
                "proposed_scope": "read_only_evidence_for_one_existing_registration"}
    except (ValueError, RecursionError):
        return {**held, "status": "HOLD_MALFORMED_OR_UNBOUND"}


def main():
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1) if len(sys.argv) == 1 else b""
    except OSError:
        raw = b""
    print(canonical(plan(raw)).decode("ascii"))
    return 2  # Diagnostic program has no success or execution exit.


if __name__ == "__main__":
    sys.exit(main())

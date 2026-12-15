"""Fixed synthetic fixtures only. No path, grant, capture, or credential arguments."""
from hashlib import sha256, sha1
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PINS = HERE / "sources.json"
FILE = "personal/w07-q03-file-greenfield-r1"
CP = ".handoff/checkpoints"
MT = ".handoff/model-tools"
Q01 = MT + "/q01-terminal-intake-r1"
Q02 = CP + "/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02"
Q04 = CP + "/W07-Q04-TRANSPORT-AND-OUTER-R2-20261214/outer-r2"
PRE = CP + "/W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214"
RT = CP + "/DF6-W07-CLOUD-ACCELERATION-002/rt"
STAGE = "platform"


def group(root, names):
    return [root + "/" + name for name in names.split()]


# The bridge build is a separate native step, not a portable FILE launch.
# These inputs are checked against the enclosing Git objects and LF SHA256
# manifest; do not treat them as executable entries of the inner launcher.
FILE_NATIVE = group(FILE, """
    file_r3_bridge.h file_r3_bridge.py file_r3_bridge_fixture.cpp
    run_file_native_bridge.py r3-held-callsite.patch
""") + group(CP, """
    DF6-W07-Q03-FILE-WRITER-DIAGNOSTIC-R3/q03_file_seq_writer_r3.cpp
    DF6-W07-Q03-FILE-COMMISSION-PREP-R1/e2_sequential_controller_r1.h
    DF6-W07-Q03-FILE-CAPTURE-BIND-R1/e2_stop_export_r1.h
    DF6-W07-Q03-FILE-MODE-REVIEW-R1/diagnostic_mode_projection.h
""")


# The proof comparison is called directly by this launcher, not by the inner one.
FILE_PROOF = group(FILE, """
    file_terminal_r1.py test_file_terminal_r1.py
    file_authority_snapshot.py test_file_authority_snapshot.py
    file_custody_readback.py test_file_custody_readback.py
    file_supervisor_r10.py test_file_supervisor_r10.py
    file_role_identity.py test_file_role_identity.py
    run_file_localservice.py test_file_localservice.py
""") + group(MT+"/q04-nc05-held-primary-probe-r1","q04_held_primary_probe.py")


# Fixed allowlist, never execute or stage files selected by a received manifest.
FILES = {
    "file": group(FILE, """
        replay_file_offline.py file-offline-replay.sha256.json
        Invoke-W07FileTerminalFixture.ps1 Get-W07SuccessorParkedAdmission.ps1
        Invoke-W07FileWithBrokerLease.ps1 Test-W07FileTerminalSettlement.ps1
        Test-W07FileWithBrokerLease.ps1 Shared-W07LaneLease.ps1 Test-W07SharedLaneLease.ps1
        file_authority_order.py test_file_authority_order.py test_file_authority_read_effect.py
        native_original_handoff.py test_native_original_handoff.py
        file_original_effect.py test_file_original_effect.py
        file_original_custody.py test_file_original_custody.py
    """) + group(CP, """
        DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1
        DF6-W07-BLOCKER-RESOLUTION-003/file_workflow_r1.py
        DF6-W07-BLOCKER-RESOLUTION-004/native_file_ports_r1.py
        DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/owned_writer_handoff.py
        DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/readback_handoff_r1.py
        DF6-W07-Q03-FILE-SPRINT-R1/custody/e2_custody_assembler_r1.py
    """) + FILE_NATIVE + FILE_PROOF,
    "dev": group(Q04, """
        admission_journal.py test_admission_journal.py test_cross_process.py
        test_reconcile_attempt.py reconcile_pair.py test_reconcile_pair.py
    """) + group(MT + "/q04-nc05-native-fixed-entry-r1", "nc05_consume.py test_nc05_consume.py")
    + group(PRE, """
        preparation.py source_compare_q04_r4b.py test_source_compare_q04_r4b.py
        preregistration_join.py test_preregistration_join.py
        registration_readiness_join.py test_registration_readiness_join.py
        persistent_readback.py test_persistent_readback.py
        signed_origins.py test_signed_origins.py public_origin_vectors.json
        origin_lifecycle.py test_origin_lifecycle.py
    """)
    + group(MT + "/q04-nc05-release-selector-r1", """
        nc05_release.py test_nc05_release.py nc05_readiness.py nc05_observer_snapshot.py
        test_nc05_readiness.py
    """)
    + group(MT + "/df-aem-001/r1", "q04_private_original.py locate.py registry.py storage.py")
    + group(Q01, "terminal_intake.py terminal_pair.py test_terminal_pair.py terminal_window.py test_terminal_window.py terminal_observation.py test_terminal_observation.py")
    + group(Q02, "q02_buffer_join.py stream_r1.py pair_join.py test_pair_join.py event_join.py test_event_join.py")
    + group(Q02, "kernel_decoder_r1.py source_join.py test_source_join.py")
    + group(Q02, "buffer_stream.py test_buffer_stream.py etl_container.py test_etl_container.py signed_source.py test_signed_source.py test_process_lifetime.py public_etl.py test_public_etl.py manifest_etl.py test_manifest_etl.py")
    + [MT + "/w07-offline-parallel-20261212-r1/q02/q02_intake.py"]
    + group(RT, "passive-snapshot.cjs passive-native-frame.cjs test-passive-snapshot.cjs")
    # Include the native step entry points and their build inputs in the same
    # commit/tree/digest check. Portable replay never invokes those executables.
    + group(Q01, """
        run_windows_clock_window.py run_sqlite_same_open.py sqlite_same_open.hpp test_sqlite_same_open.cpp
        q01_candidate_factory.hpp test_q01_candidate_factory.cpp q01_terminal_candidate.hpp q01_read_vfs.hpp q01_reader_owner.hpp
    """)
    + group(CP + "/W07-Q02-Q04-NATIVE-LINK-AND-Q03-ORDER-20261214/q02", """
        run_windows_metadata.py test_windows_range.py q02_synthetic_pair_r1.cpp
    """)
    + group(RT, """
        replay-compiled-frame.py joined-passive-export.h test-passive-worker.cxx
        test-passive-export.cxx native-frame-r3-receipt.json passive-native-frame.h
        terminal-lifecycle-win.h test-passive-lifecycle.cxx
        callback-tail-win.h test-passive-tail.cxx
        owned-listener-win.h test-passive-owner.cxx tail-endpoint.py
    """)
    + group(CP + "/W07-Q04-BINDING-CODEC-OFFLINE-20261214", "replay_record.py codec.c")
    + group(CP + "/W07-R2-NATIVE-COMPILE-AND-DEFENSIVE-20261214/q04", """
        nc05_control_hash_r1.c run_synthetic_linux.py
    """)
    + group(CP, """
        DF6-W07-CLOUD-ACCELERATION-013/service/business_service_r13.cpp
        DF6-W07-CLOUD-ACCELERATION-013/service/business_role_r13.py
        DF6-W07-CLOUD-ACCELERATION-013/service/run_business_bundle_r13.py
        DF6-W07-CLOUD-ACCELERATION-013/service/test_resident_role_r13.py
        DF6-W07-CLOUD-ACCELERATION-012/service/business_service_r12.cpp
        DF6-W07-CLOUD-ACCELERATION-012/service/business_role_r12.py
        DF6-W07-CLOUD-ACCELERATION-012/service/run_business_bundle_r12.py
        DF6-W07-CLOUD-ACCELERATION-011/service/service-host-r11.cpp
        DF6-W07-CLOUD-ACCELERATION-011/service/run_native_service_r11.py
        Q01-Commissioned-D1-20261212/commissioned_d1.inc
        Q01-Commissioned-D2-20261212/read_window.inc
        DF6-W07-CONTROLLED-PROGRESS-003/C/Q01/linux-component-link.json
        DF6-W07-CONTROLLED-PROGRESS-008/q01_same_open_win32_008.cpp
        DF6-W07-CONTROLLED-PROGRESS-008/q03_rt_passive_008.h
        DF6-W07-CONTROLLED-PROGRESS-008/q03_rt_passive_008.cpp
        W07-Q03-DOCS-AND-FOUR-LANE-20261214/q02_fixture_pair_r2.cpp
        W07-Q03-EF-Single-Run-H1-20261212/readiness.cjs
        W07-Q03-RT-Ready-F2-20261212/ready.cjs
        W07-Q03-RT-Drain-R1-20261212/drain.cjs
        W07-Shared-ETW-Interlock-R1-20261212/interlock.cjs
        W07-Q03-RT-Joined-Shape-R1-20261212/join.cjs
        W07-Q03-RT-Terminal-Envelope-R1-20261212/terminal.cjs
        W07-Q03-RT-Composed-R1-20261212/compose.cjs
    """),
}


# R15 key-path components are fixed build inputs; no production entry point.
R15_DEV = ['.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt/controller-receipts-r15.h', '.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt/test-controller-r15.cxx', '.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-015/shared/Read-W07RetainedSlotR15.ps1', '.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-015/shared/Test-W07RetainedSlotR15.ps1', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/B/observer/q04_cut_bytes_r1.h', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/B/registration_wire_view.h', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/bounded_producer.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/test_bounded_producer.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-003/A/nc05_guard_projected_r1.c', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-003/A/nc05_projection_r1.h', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-003/B/observer/observer_private_cut_r1.c', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-003/B/observer/observer_private_cut_r1.h', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-004/A/nc05_held_registration_review_r2_c5287_candidate.c', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-004/B/nc05_lease_continuity_r1.h', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-004/B/nc05_registration_cut_r1.c', '.handoff/checkpoints/DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1', '.handoff/checkpoints/W07-Q04-BINDING-CODEC-OFFLINE-20261214/codec.c', '.handoff/checkpoints/W07-Q04-R1-NATIVE-ENTRY-AND-ABI-20261214/controller_transport_entry_r1.c', '.handoff/checkpoints/W07-Q04-R1-NATIVE-ENTRY-AND-ABI-20261214/executor_entry_r2.c', '.handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-guard-r1/nc05_guard_ports_r1.h', '.handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-life-ef6-r2/server_lifecycle.c', '.handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-life-ef6-r2/testonly/windows.h', '.handoff/checkpoints/W07-Q04-SEVEN-PORT-CANDIDATES-20261214/q04-tail-r1/nc05_tail_r1.inc', '.handoff/checkpoints/W07-R2-NATIVE-COMPILE-AND-DEFENSIVE-20261214/q04/nc05_control_hash_r1.c', '.handoff/model-tools/q04-controller-r15/channel_join_r15.inc', '.handoff/model-tools/q04-controller-r15/inputs.json', '.handoff/model-tools/q04-controller-r15/peer_hold_r15.inc', '.handoff/model-tools/q04-controller-r15/run.py', '.handoff/model-tools/q04-controller-r15/slot_r15.c', '.handoff/model-tools/q04-controller-r15/slot_r15.h', '.handoff/model-tools/q04-controller-r15/synthetic.c', '.handoff/model-tools/q04-controller-r15/test_peer_hold.c', '.handoff/model-tools/q04-fresh-compile-rnew-01/nc05_terminal_observer_r1.h', '.handoff/model-tools/q04-nc05-held-registration-review-r1/libsodium-msvc-vendor-package-pin-r1.json', '.handoff/model-tools/q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h', '.handoff/model-tools/q04-nc05-ipc-byte-read-r2/nc05_controller_enrollment_byte_r2.h', '.handoff/model-tools/q04-nc05-ipc-byte-read-r2/nc05_ipc_client_byte_r2.c', '.handoff/model-tools/q04-nc05-ipc-byte-read-r2/nc05_ipc_client_byte_r2.h', '.handoff/model-tools/q04-nc05-ipc-byte-read-r2/nc05_ipc_lender_byte_r2.c', '.handoff/model-tools/q04-nc05-ipc-client-r1/nc05_ipc_wire_r1.h', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_at_use_r1.c', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_at_use_r1.h', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_consume.py', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_controller_rx_r1.c', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_controller_rx_r1.h', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_server_channel_r1.c', '.handoff/model-tools/q04-nc05-native-fixed-entry-r1/nc05_server_channel_r1.h', '.handoff/model-tools/q04-nc05-native-registration-provider-r1/nc05_trusted_registration_read_lease_r1.h']
R15_FILE_OUTER = ['.handoff/checkpoints/DF6-W07-Q03-FILE-SPRINT-R1/authority/e1_verified_endpoint_join.cjs', 'personal/w07-q03-file-greenfield-r1/file_positive_e1_r15.cjs', 'personal/w07-q03-file-greenfield-r1/file_positive_r15.h', 'personal/w07-q03-file-greenfield-r1/file_positive_r15.py', 'personal/w07-q03-file-greenfield-r1/r3-positive-callsite.patch', 'personal/w07-q03-file-greenfield-r1/run_file_positive_r15.py', 'personal/w07-q03-file-greenfield-r1/test_file_positive_e1_r15.cjs']
R15_FILE_INNER = []
FILES["dev"] += [p for p in R15_DEV if p not in FILES["dev"]]
FILES["file"] += [p for p in R15_FILE_OUTER + R15_FILE_INNER if p not in FILES["file"]]
R16_DEV = ['.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt/controller-receipts-r15.h', '.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt/test-controller-r15.cxx', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-001/build-pins.json', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-001/split_inventory.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/bounded_producer.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/output_r16.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/q02_output_r16.cpp', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/stop_recovery_r16.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/test_output_r16.py', '.handoff/checkpoints/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02/test_stop_recovery_r16.py', '.handoff/checkpoints/W07-Q02-CAL-ROUTE-01-20261212/route.cjs', '.handoff/checkpoints/W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214/future_isolation_r16.py', '.handoff/checkpoints/W07-Q04-FIRST-REGISTRATION-GAPS-R4B-20261214/test_future_isolation_r16.py', '.handoff/model-tools/q04-controller-r15/closure_r16.py', '.handoff/model-tools/q04-controller-r15/observer_r16.c', '.handoff/model-tools/q04-controller-r15/observer_r16.h', '.handoff/model-tools/q04-controller-r15/protected_r16.c', '.handoff/model-tools/q04-controller-r15/protected_r16.h', '.handoff/model-tools/q04-controller-r15/run.py', '.handoff/model-tools/q04-controller-r15/test_observer_r16.c', '.handoff/model-tools/q04-controller-r15/test_protected_r16.c']
R16_FILE_OUTER = ['personal/w07-q03-file-greenfield-r1/file_positive_e1_r15.cjs', 'personal/w07-q03-file-greenfield-r1/file_role_join_r16.py', 'personal/w07-q03-file-greenfield-r1/test_file_positive_e1_r15.cjs', 'personal/w07-q03-file-greenfield-r1/test_file_role_join_r16.py']
FILES["dev"] += [p for p in R16_DEV if p not in FILES["dev"]]
FILES["file"] += [p for p in R16_FILE_OUTER if p not in FILES["file"]]


R23_DEV_INPUTS = [".handoff/model-tools/w07-shared-r20/held_acl_r20.py",".handoff/model-tools/q02-personal-r20/held_read_r20.py",".handoff/model-tools/q02-personal-r20/test_held_read_r20.py",".handoff/model-tools/q02-personal-r20/observe_finished_fixture_r20.py",".handoff/model-tools/q02-personal-r20/test_observe_finished_fixture_r20.py",".handoff/model-tools/q02-personal-r21/workspace_selection_r21.py",".handoff/model-tools/q02-personal-r21/test_workspace_selection_r21.py",".handoff/model-tools/q02-workspace-r22/selected_native_context_r22.py",".handoff/model-tools/q02-workspace-r22/test_selected_native_context_r22.py",".handoff/model-tools/q02-personal-r19/personal_read_r19.py",".handoff/model-tools/q02-personal-r19/test_personal_read_r19.py",".handoff/model-tools/file-observer-b-r22/test_file_observer_b_r22.cpp",".handoff/model-tools/q02-app-r23/context_state_r23.py",".handoff/model-tools/q02-app-r23/test_context_state_r23.py"]
R23_FILE_OUTER = [".handoff/model-tools/file-observer-b-r22/file_observer_b_r22.h",".handoff/model-tools/file-observer-b-r22/file_observer_b_r22.cpp",".handoff/model-tools/file-observer-b-r22/file_e2_observer_b23.cpp","personal/w07-q03-file-greenfield-r1/file_e2_native_b23.py","personal/w07-q03-file-greenfield-r1/test_file_e2_native_b23.py","personal/w07-q03-file-greenfield-r1/test_readonly_loan_r22.py"]
FILES["dev"] += [p for p in R23_DEV_INPUTS if p not in FILES["dev"]]
FILES["file"] += [p for p in R23_FILE_OUTER if p not in FILES["file"]]

R24_DEV_INPUTS = [".handoff/model-tools/q02-app-r24/context_reconcile_r24.py",".handoff/model-tools/q02-app-r24/test_context_reconcile_r24.py",".handoff/model-tools/q04-custody-r24/custody_r24.c",".handoff/model-tools/q04-custody-r24/custody_r24.h",".handoff/model-tools/q04-custody-r24/test_custody_r24.c",".handoff/model-tools/q04-custody-r24/run.py",".handoff/model-tools/q04-registrar-cursor-r21/nc05_held_registration_review_r2_c5287_cursor_r21.c",".handoff/model-tools/w07-shared-r24/held_policy_r24.py",".handoff/model-tools/w07-shared-r24/test_held_policy_r24.py",".handoff/model-tools/w07-role-rights-r21/role_rights_r21.py"]
R24_FILE_INPUTS = ["personal/w07-q03-file-greenfield-r1/file_delivery_r24.py","personal/w07-q03-file-greenfield-r1/test_file_delivery_r24.py"]
FILES["dev"] += R24_DEV_INPUTS
FILES["file"] += R24_FILE_INPUTS


R25_Q02 = [".handoff/model-tools/q02-app-r25/context_coverage_r25.py",".handoff/model-tools/q02-app-r25/test_context_coverage_r25.py"]
R25_SHARED = [".handoff/model-tools/w07-shared-r25/held_reader_r25.py",".handoff/model-tools/w07-shared-r25/test_held_reader_r25.py"]
R25_Q04 = [".handoff/model-tools/q04-enrollment-r25/enrollment_r25.h",".handoff/model-tools/q04-enrollment-r25/enrollment_r25.c",".handoff/model-tools/q04-enrollment-r25/test_enrollment_r25.c",".handoff/model-tools/q04-enrollment-r25/run.py"]
R25_FILE = ["personal/w07-q03-file-greenfield-r1/file_ordered_delivery_r25.py","personal/w07-q03-file-greenfield-r1/test_ordered_delivery_r25.py"]
FILES["dev"] += R25_Q02 + R25_SHARED + R25_Q04
FILES["file"] += R25_FILE


R26_Q02 = [".handoff/model-tools/q02-app-r26/selected_index_r26.py",".handoff/model-tools/q02-app-r26/test_selected_index_r26.py"]
R26_SHARED = [".handoff/model-tools/w07-shared-r26/state_continuity_r26.py",".handoff/model-tools/w07-shared-r26/test_state_continuity_r26.py"]
R26_Q04 = [".handoff/model-tools/q04-controller-r26/run.py",".handoff/model-tools/q04-controller-r26/providers_r26.h"]
R26_CODEX = [".handoff/model-tools/q04-release-r26/prelink.py",".handoff/model-tools/q04-release-r26/test_prelink.py"]
R26_FILE = ["personal/w07-q03-file-greenfield-r1/file_commission_r26.py","personal/w07-q03-file-greenfield-r1/test_file_commission_r26.py"]
FILES["dev"] += R26_Q02 + R26_SHARED + R26_Q04 + R26_CODEX
FILES["file"] += R26_FILE


R27_INPUTS = [".handoff/model-tools/w07-continuity-r27/channel_r27.py",".handoff/model-tools/w07-continuity-r27/file_entry_r27.py",".handoff/model-tools/w07-continuity-r27/file_model_r27.py",".handoff/model-tools/w07-continuity-r27/test_r27.py",".handoff/model-tools/w07-continuity-r27/tls_model_r27.py",".handoff/model-tools/w07-continuity-r27/witness_r27.py",".handoff/model-tools/w07-continuity-r27/test_native_file_r27.py"]
FILES["dev"] += R27_INPUTS


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def program(name):
    # shutil.which may prepend the current directory on older Windows Python.
    global STAGE
    STAGE = "dependency:" + name
    filename = name + (".exe" if sys.platform == "win32" else "")
    for directory in os.get_exec_path():
        path = Path(directory) / filename
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            return str(path)
    raise ValueError("missing dependency: " + name)


def snapshot(stage=None, pins=None):
    global STAGE
    git_exe = program("git")
    # Do not inherit a different checkout, follow replace refs or fetch missing
    # trees. The protocol allowlist covers Git versions before NO_LAZY_FETCH.
    git_env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    git_env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
    result = {}
    for label, names in FILES.items():
        STAGE = "identity:" + label
        require(len(names) == len(set(names)), "duplicate fixed input")
        base = ROOT / label
        require((base / ".git").exists() and base.resolve() == base, "missing checkout")
        def git(*args):
            return sp.check_output([git_exe, "--no-replace-objects", "-C", str(base), *args],
                                   env=git_env, timeout=15, stderr=sp.PIPE)
        head, tree = git("rev-parse", "HEAD", "HEAD^{tree}").decode("ascii").splitlines()
        require(all(re.fullmatch("[0-9a-f]{40}", s) for s in (head, tree)), "invalid revision")
        if pins is not None:
            require(pins[label]["commit"] == head and pins[label]["tree"] == tree,
                    "source revision mismatch")
        # One bounded tree query per checkout rather than one Git startup per file.
        blobs = {}
        for row in git("ls-tree", "-rz", "--full-tree", head, "--", *names).split(b"\0"):
            if row:
                meta, path = row.decode("ascii").split("\t", 1)
                mode, kind, oid = meta.split()
                require(kind == "blob" and mode in ("100644", "100755"), "invalid input type")
                blobs[path] = oid
        digests = {}
        file_manifest = FILE + "/file-offline-replay.sha256.json"
        for name in names:
            STAGE = "input:" + label + "/" + name
            source = base / name
            require(source.resolve() == source and source.is_file(), "invalid path")
            raw = source.read_bytes().replace(b"\r\n", b"\n")
            require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == blobs.get(name),
                    "modified or untracked fixture")
            if name == file_manifest:
                inner = json.loads(raw)
            digests[name] = sha256(raw).hexdigest()
            if stage is not None:
                dest = stage / label / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)
        if label == "file":
            STAGE = "manifest:file"
            outer_only = {file_manifest, FILE + "/replay_file_offline.py", *FILE_NATIVE, *FILE_PROOF, *R15_FILE_OUTER, *R16_FILE_OUTER, *R23_FILE_OUTER, *R24_FILE_INPUTS, *R25_FILE, *R26_FILE}
            require(inner == {k:v for k,v in digests.items() if k not in outer_only},
                    "FILE dependency list or digest mismatch")
        result[label] = {"commit": head, "tree": tree, "sha256": digests}
    return result


TEST = """
import json,sys,unittest
suite=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:])
if any(s.countTestCases()==0 for s in suite): raise SystemExit(2)
r=unittest.TextTestRunner().run(suite)
if not r.wasSuccessful() or r.skipped or r.expectedFailures: raise SystemExit(3)
print(json.dumps(dict(passed=r.testsRun)))
"""


def failure_summary(exc):
    # Never include child commands, local paths, tracebacks or free-form messages.
    stdout = exc.stdout or b""
    stderr = exc.stderr or b""
    text = stderr.decode("utf-8", "replace")
    hints = ("AssertionError", "FileNotFoundError", "PermissionError", "TimeoutExpired",
             "ModuleNotFoundError", "OperationalError", "CalledProcessError", "RuntimeError",
             "SyntaxError", "ImportError", "ValueError", "TypeError", "KeyError")
    names = re.findall(r"^(?:ERROR|FAIL): (test_[A-Za-z0-9_]{1,100})(?= |$)", text, re.M)
    return {"stdout_sha256": sha256(stdout).hexdigest(), "stderr_sha256": sha256(stderr).hexdigest(),
            "stderr_bytes": len(stderr), "stdout_bytes": len(stdout),
            "test_methods": sorted(set(names))[:20], "exception_hints": [n for n in hints if n in text]}


def verified_snapshot(root, report):
    global STAGE
    STAGE = "manifest"
    manifest = PINS.read_bytes().replace(b"\r\n", b"\n")
    pins = json.loads(manifest.decode("utf-8"))
    observed = snapshot(root, pins)
    STAGE = "manifest"
    require(observed == pins, "source revision or digest mismatch")
    report["manifest_lf_sha256"] = sha256(manifest).hexdigest()
    report["sources"] = {k: v["commit"] for k, v in observed.items()}


def stage_hosted_native(report):
    """Publish source bytes only. This step does not compile, run or grant access."""
    global STAGE
    STAGE = "hosted:platform"
    expected = {
        "GITHUB_ACTIONS": "true", "RUNNER_ENVIRONMENT": "github-hosted", "RUNNER_ARCH": "X64",
        "GITHUB_REPOSITORY": "eleancorleone-png/DistillFlow", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_REF": "refs/heads/personal/w07-r4-windows-replay", "GITHUB_EVENT_NAME": "push",
    }
    require(sys.platform == "win32" and sys.maxsize == 2**63-1
            and all(os.environ.get(k) == v for k, v in expected.items())
            and Path(os.environ.get("GITHUB_WORKSPACE", "")) == ROOT, "not hosted replay")
    STAGE = "hosted:destination"
    output = ROOT / "r6-native"
    require(not os.path.lexists(output), "native source directory already exists")
    # Same-volume rename on Windows: no partially verified tree, no overlay.
    # Publish both trees together. The portable FILE run still uses a fresh copy.
    with tempfile.TemporaryDirectory(prefix="df-stage-", dir=ROOT) as tmp:
        mirror = Path(tmp) / "mirror"
        verified_snapshot(mirror, report)
        STAGE = "hosted:publish"
        mirror.rename(output)
    report.update(status="staged_synthetic_sources_only", dev_inputs=len(FILES["dev"]),
                  file_inputs=len(FILES["file"]), executed=False, etw_started=False)


def main(report):
    global STAGE
    if sys.argv[1:] == ["--stage-hosted-native"]:
        return stage_hosted_native(report)
    native = sys.platform == "win32"
    require((native and not sys.argv[1:]) or
            (sys.platform == "linux" and sys.argv[1:] == ["--linux-fixtures"]), "wrong platform mode")
    STAGE = "dependency:python"
    import sqlite3
    require(sys.version_info >= (3, 10) and sys.maxsize == 2**63-1 and
            sqlite3.sqlite_version_info >= (3, 37) and not sys.flags.optimize, "unsupported Python/SQLite")
    report["sqlite"] = sqlite3.sqlite_version
    pwsh = program("pwsh")
    node = program("node")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("PYTHON", "NODE_"))}
    version = sp.check_output([node, "--version"], env=env, timeout=15, stderr=sp.PIPE).decode("ascii").strip()
    match = re.fullmatch(r"v([0-9]+)\.[0-9]+\.[0-9]+", version)
    require(match and int(match[1]) >= 18, "Node.js 18+ required")
    report["node"] = version
    py = [sys.executable, "-B", "-I", "-S"]
    local = [sys.executable, "-B", "-E", "-s", "-S", "-c", TEST]
    STAGE = "scratch"
    with tempfile.TemporaryDirectory(prefix="df2-") as tmp:
        root = Path(tmp)
        verified_snapshot(root, report)
        env.update(TMP=tmp, TEMP=tmp, TMPDIR=tmp, POWERSHELL_TELEMETRY_OPTOUT="1")
        def check(lane, cwd, cmd):
            global STAGE
            STAGE = lane
            # The inner FILE launcher looks up pwsh again in its isolated directory.
            child_env = env
            if lane == "FILE":
                child_env = dict(env, PATH=os.pathsep.join([str(Path(pwsh).parent), *os.get_exec_path()]))
            child = sp.run(cmd, cwd=cwd, env=child_env, capture_output=True, timeout=240, check=True)
            value = json.loads(child.stdout.decode("utf-8-sig"))
            if lane == "FILE":
                require(value["platform"] == sys.platform and value["scope"] == "synthetic_only"
                        and value["acceptance"] is False, "FILE verdict")
                n = value["unittest"]["passed"]
                shared = value["shared"]
                require(shared["fixture_only"] is True and shared["unresolved_held_preserved"] is True
                        and all(shared[k] is False for k in ("etw_started", "real_slot_touched", "acceptance"))
                        and (shared["lanes"], shared["cross_process_busy"], shared["wrong_lane"],
                             shared["stale_scope"], shared["synthetic_settlements"]) == (3, 9, 6, 9, 2),
                        "shared fixture verdict")
                terminal = value["terminal"]
                require(terminal["r3_e2_bound"] is True and terminal["r3_e2_holds"] == 3
                        and all(terminal[k] is False for k in
                                ("production_terminal_bound", "actual_etl_read", "etw_started")),
                        "FILE synthetic E2 terminal verdict")
                report["file_detail"] = value
            else:
                n = value["passed"]
                if lane in ("FILE:terminal-proof", "FILE:authority", "FILE:custody", "FILE:supervisor", "FILE:role-identity", "FILE:role-gate", "FILE:localservice-guard", "FILE:role-join"):
                    require(value["scope"] == "synthetic_only" and value["status"] == "HOLD_UNCOMMISSIONED"
                            and value["protected_provider_bound"] is False
                            and value["accepted"] is False and value["retry"] is False,
                            "FILE terminal proof verdict")
                    if lane == "FILE:authority":
                        require(value["ed25519_verified"] is True, "FILE signature test verdict")
                    if lane == "FILE:role-gate":
                        require(value["reaped"] is True and value["identity_checks"]==1
                                and value["compare_requests"]==0 and value["same_principal"] is True
                                and value["identity_backend"]==("win32_token_user" if native else "linux_uid"),
                                "FILE role separation verdict")
                        report["file_role_gate"]=value
                    if lane == "FILE:supervisor":
                        require(all(value[k] is True for k in ("supervised","health","stopped","reaped"))
                                and value["verified_signatures"]==12,"FILE supervisor verdict")
                if lane == "FILE:role-join":
                    require(value["etw_started"] is False and value["role_join"] is True, "FILE role join verdict")
                if lane in ("Q04:prereg", "Q04:registration", "Q04:persistent", "Q04:signed", "Q04:lifecycle", "Q04:future"):
                    require(value["scope"] == "synthetic_only" and value["history"] == "UNKNOWN"
                            and value["decision"] == "HOLD" and value["registered"] is False
                            and value["accepted"] is False, "Q04 preregistration verdict")
                    if lane in ("Q04:registration", "Q04:persistent", "Q04:signed", "Q04:lifecycle", "Q04:future"):
                        require(value["retry"] is False, "Q04 registration retry")
                    if lane in ("Q04:signed","Q04:lifecycle"):
                        require(value["ed25519_verified"] is True, "Q04 signature test verdict")
                    if lane == "Q04:lifecycle":
                        require(value["lifecycle_verified"] is True, "Q04 lifecycle test verdict")
                if lane == "Q04:future":
                    require(value["future_qualified"] is False and value["retry"] is False, "future research verdict")
                if lane == "RT":
                    require(value["qualified"] is False and value["scope"] == "synthetic"
                            and value["decision"] == "HOLD" and value["native"] == "not_run"
                            and value["crossLanguage"] is False, "RT verdict")
                    report["rt_cross_language"] = value["crossLanguage"]
                group_name = lane.partition(":")[0]
                if group_name in ("Q01", "Q02"):
                    require(value["synthetic"] is True and value["accepted"] is False and
                            value["status"] == {"Q01":"HOLD_NO_LINK", "Q02":"HOLD_NOT_ARMABLE"}[group_name],
                            "unexpected lane verdict")
            if lane == "Q02:stop-recovery":
                require(all(value[k] is False for k in ("retry", "etw_started", "native_bound_proven")) and value["stopEffect"] == "UNVERIFIED", "recovery-only verdict")
            require(type(n) is int and n > 0, "empty suite")
            report["passed"][lane] = n
        dev = root / "dev"
        file = root / "file" / FILE
        check("FILE", file, py + ["replay_file_offline.py"] + sys.argv[1:])
        check("FILE:role-join", file, py + ["test_file_role_join_r16.py"])
        check("FILE:terminal-proof", file, py + ["test_file_terminal_r1.py"])
        check("FILE:authority", file, py + ["test_file_authority_snapshot.py"])
        check("FILE:custody", file, py + ["test_file_custody_readback.py"])
        check("FILE:supervisor", file, py + ["test_file_supervisor_r10.py"])
        check("FILE:role-identity", file, py + ["test_file_role_identity.py"])
        check("FILE:role-gate", file, py + ["test_file_role_identity.py","--run-once"])
        check("FILE:localservice-guard", file, py + ["test_file_localservice.py"])
        check("Q04", dev/Q04, local + ["test_admission_journal", "test_cross_process",
                                      "test_reconcile_attempt", "test_reconcile_pair"])
        check("Q04:future", dev, py + [PRE + "/test_future_isolation_r16.py"])
        check("Q04:prereg", dev, py + [PRE + "/test_preregistration_join.py"])
        check("Q04:registration", dev, py + [PRE + "/test_registration_readiness_join.py"])
        check("Q04:persistent", dev, py + [PRE + "/test_persistent_readback.py"])
        check("Q04:signed", dev, py + [PRE + "/test_signed_origins.py"])
        check("Q04:lifecycle", dev, py + [PRE + "/test_origin_lifecycle.py"])
        check("Q01", dev, py + [Q01 + "/test_terminal_pair.py"])
        check("Q01:window", dev, py + [Q01 + "/test_terminal_window.py"])
        check("Q01:observation", dev, py + [Q01 + "/test_terminal_observation.py"])
        check("Q02", dev, py + [Q02 + "/test_pair_join.py"])
        check("Q02:events", dev, py + [Q02 + "/test_event_join.py"])
        check("Q02:source", dev, py + [Q02 + "/test_source_join.py"])
        check("Q02:stream", dev, py + [Q02 + "/test_buffer_stream.py"])
        check("Q02:container", dev, py + [Q02 + "/test_etl_container.py"])
        check("Q02:signed", dev, py + [Q02 + "/test_signed_source.py"])
        check("Q02:identity", dev, py + [Q02 + "/test_process_lifetime.py"])
        check("Q02:public-parser", dev, py + [Q02 + "/test_public_etl.py"])
        check("Q02:manifest-parser", dev, py + [Q02 + "/test_manifest_etl.py"])
        check("Q02:stop-recovery", dev, py + [Q02 + "/test_stop_recovery_r16.py"])
        check("Q02:bounded-producer", dev, py + [Q02 + "/test_bounded_producer.py"])
        check("RT", dev, [node, RT + "/test-passive-snapshot.cjs"])
        STAGE = "cleanup"
    report["status"] = "passed_synthetic_only"


if __name__ == "__main__":
    out = {"scope":"synthetic_only", "platform":sys.platform, "acceptance":False,
           "status":"failed", "passed":{}}
    try:
        main(out)
    except Exception as exc:
        out.update(failed_stage=STAGE, error=type(exc).__name__)
        if isinstance(exc, (sp.CalledProcessError, sp.TimeoutExpired)):
            out["diagnostics"] = failure_summary(exc)
        if isinstance(exc, sp.CalledProcessError):
            out["exit_code"] = exc.returncode
        if type(exc) is ValueError:
            out["reason"] = str(exc)
        print(json.dumps(out, sort_keys=True))
        sys.exit(1)
    print(json.dumps(out, sort_keys=True))

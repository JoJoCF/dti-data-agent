import time
from pathlib import Path

from agent_core.interlocks import (
    check_timeout,
    compute_sha256,
    safe_read_csv,
    validate_output_path,
    write_audit_log,
)
from agent_core.schemas import GateAction, PipelineReport, RowResult


def run_pipeline(
    input_csv: Path,
    output_dir: Path,
    audit_dir: Path,
    timeout_sec: float = 30.0,
) -> PipelineReport:
    """W2 Phase 1: I/O interlocks, audit logging, and edge-case circuit breakers."""
    start_time = time.monotonic()

    # 1. Pre-flight interlocks
    validate_output_path(input_csv, output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    input_sha256 = compute_sha256(input_csv)
    rows = safe_read_csv(input_csv)
    check_timeout(start_time, timeout_sec)

    # 2. Row processing (Phase 1 baseline: preserve original values, default PASS)
    results: list[RowResult] = []
    for idx, row in enumerate(rows, start=1):
        check_timeout(start_time, timeout_sec)
        row_id = row.get("row_id") or f"ROW_{idx:03d}"
        results.append(
            RowResult(
                row_id=row_id,
                gate=GateAction.PASS,
                error_type="NONE",
                original_values=dict(row),
                cleaned_values=dict(row),
                reason="Phase 1 baseline passthrough",
            )
        )

    # 3. Audit log & strict report
    audit_log_path = write_audit_log(
        audit_dir=audit_dir,
        input_csv=input_csv,
        input_sha256=input_sha256,
        total_input_rows=len(rows),
        total_output_rows=len(results),
    )
    check_timeout(start_time, timeout_sec)

    return PipelineReport(
        input_sha256=input_sha256,
        total_input_rows=len(rows),
        total_output_rows=len(results),
        audit_log_path=audit_log_path,
        results=results,
    )

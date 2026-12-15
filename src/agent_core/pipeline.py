import time
from pathlib import Path

from agent_core.detectors import detect_row_anomalies
from agent_core.interlocks import (
    check_timeout,
    compute_sha256,
    safe_read_csv,
    validate_output_path,
    write_audit_log,
)
from agent_core.reconciler import reconcile_row
from agent_core.schemas import PipelineReport, RowResult


def run_pipeline(
    input_csv: Path,
    output_dir: Path,
    audit_dir: Path,
    timeout_sec: float = 30.0,
) -> PipelineReport:
    """W2 Phase 3: Full deterministic pipeline (Interlocks + LAED + TabClean)."""
    start_time = time.monotonic()

    # 1. Pre-flight interlocks
    validate_output_path(input_csv, output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    input_sha256 = compute_sha256(input_csv)
    rows = safe_read_csv(input_csv)
    check_timeout(start_time, timeout_sec)

    # 2. Row processing (per-run isolated state for T16 idempotency)
    seen_exact: set[tuple[str, ...]] = set()
    seen_fuzzy: set[tuple[str, str]] = set()
    results: list[RowResult] = []

    for idx, row in enumerate(rows, start=1):
        check_timeout(start_time, timeout_sec)
        row_id = row.get("row_id") or f"ROW_{idx:03d}"

        detection = detect_row_anomalies(row, seen_exact, seen_fuzzy)
        if detection is not None:
            gate, error_type, reason = detection
            cleaned_values = dict(row)
        else:
            gate, error_type, cleaned_values, reason = reconcile_row(row)

        results.append(
            RowResult(
                row_id=row_id,
                gate=gate,
                error_type=error_type,
                original_values=dict(row),
                cleaned_values=cleaned_values,
                reason=reason,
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

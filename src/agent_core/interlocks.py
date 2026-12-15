import csv
import hashlib
import io
import json
import time
from pathlib import Path


def compute_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_output_path(input_csv: Path, output_dir: Path) -> None:
    """Interlock: forbid writing into the input file's directory or any 'raw' directory."""
    in_parent = input_csv.resolve().parent
    out_resolved = output_dir.resolve()
    if out_resolved == in_parent or "raw" in out_resolved.parts:
        raise PermissionError(
            f"Interlock triggered: writing to protected path '{output_dir}' is forbidden."
        )


def check_timeout(start_time: float, timeout_sec: float) -> None:
    """Circuit breaker: abort immediately if execution exceeds timeout_sec."""
    if (time.monotonic() - start_time) > timeout_sec:
        raise TimeoutError(f"Circuit breaker triggered: exceeded {timeout_sec}s timeout.")


def safe_read_csv(input_csv: Path) -> list[dict[str, str]]:
    """Read UTF-8 CSV safely. Empty files return []; malformed encoding raises ValueError."""
    raw_bytes = input_csv.read_bytes()
    if not raw_bytes:
        return []

    if b"\x00" in raw_bytes:
        raise ValueError(f"Malformed CSV encoding (null bytes detected): {input_csv}")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"Malformed CSV encoding (invalid UTF-8): {input_csv}") from exc

    if not text.strip():
        return []

    reader = csv.DictReader(io.StringIO(text))
    return [dict(row) for row in reader]


def write_audit_log(
    audit_dir: Path,
    input_csv: Path,
    input_sha256: str,
    total_input_rows: int,
    total_output_rows: int,
) -> Path:
    audit_dir.mkdir(parents=True, exist_ok=True)
    log_path = audit_dir / f"audit_{input_sha256[:12]}.json"
    payload = {
        "input_file": str(input_csv),
        "input_sha256": input_sha256,
        "total_input_rows": total_input_rows,
        "total_output_rows": total_output_rows,
    }
    log_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return log_path

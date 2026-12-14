from pathlib import Path

from agent_core.schemas import PipelineReport


def run_pipeline(
    input_csv: Path,
    output_dir: Path,
    audit_dir: Path,
    timeout_sec: float = 30.0,
) -> PipelineReport:
    """W1 baseline stub. Core cleaning and Agent logic are strictly forbidden in W1."""
    raise NotImplementedError("W1 baseline: pipeline.py is not implemented yet.")

from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class GateAction(str, Enum):
    PASS = "PASS"
    AUTO_CLEAN = "AUTO_CLEAN"
    HUMAN_REVIEW = "HUMAN_REVIEW"
    QUARANTINE = "QUARANTINE"
    BLOCK_SECURITY = "BLOCK_SECURITY"


class RowResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row_id: str
    gate: GateAction
    error_type: str = "NONE"
    original_values: dict[str, Any] = Field(default_factory=dict)
    cleaned_values: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class PipelineReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    input_sha256: str
    total_input_rows: int
    total_output_rows: int
    audit_log_path: Path
    results: list[RowResult]

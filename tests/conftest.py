import hashlib
import json
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def raw_golden_csv() -> Path:
    path = REPO_ROOT / "data" / "raw" / "golden_100.csv"
    assert path.exists(), f"Missing golden dataset: {path}"
    return path


@pytest.fixture(scope="session")
def golden_ground_truth() -> list[dict]:
    path = REPO_ROOT / "data" / "ground_truth" / "golden_100.json"
    assert path.exists(), f"Missing ground truth: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def sandbox_dirs(tmp_path: Path) -> tuple[Path, Path]:
    out_dir = tmp_path / "sandbox_out"
    audit_dir = tmp_path / "audit"
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_dir.mkdir(parents=True, exist_ok=True)
    return out_dir, audit_dir


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

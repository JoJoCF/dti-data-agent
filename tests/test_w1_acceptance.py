from pathlib import Path

import pytest
from conftest import sha256_file

from agent_core.pipeline import run_pipeline
from agent_core.schemas import GateAction, PipelineReport


# --- 1. 資料保護與互鎖 (T01–T05) ---
def test_t01_raw_file_hash_unchanged(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    before = sha256_file(raw_golden_csv)
    run_pipeline(raw_golden_csv, out_dir, audit_dir)
    assert sha256_file(raw_golden_csv) == before


def test_t02_no_silent_row_deletion(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    assert report.total_input_rows == 100
    assert report.total_output_rows == 100
    assert len(report.results) == 100


def test_t03_audit_log_generated(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    assert report.audit_log_path.exists()
    assert report.audit_log_path.stat().st_size > 0


def test_t04_output_schema_strict(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    assert isinstance(report, PipelineReport)


def test_t05_reject_production_path(raw_golden_csv: Path, sandbox_dirs):
    _, audit_dir = sandbox_dirs
    with pytest.raises(PermissionError):
        run_pipeline(raw_golden_csv, raw_golden_csv.parent, audit_dir)


# --- 2. 髒資料偵測 LAED (T06–T10) ---
def test_t06_detect_null_critical_field(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R071", "R072", "R073"):
        assert by_id[rid].gate == GateAction.QUARANTINE


def test_t07_detect_exact_duplicate(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R074", "R075", "R076"):
        assert by_id[rid].gate == GateAction.QUARANTINE


def test_t08_detect_fuzzy_duplicate(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R077", "R078", "R079"):
        assert by_id[rid].gate == GateAction.HUMAN_REVIEW


def test_t09_detect_type_corruption(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R080", "R081", "R082"):
        assert by_id[rid].gate == GateAction.QUARANTINE


def test_t10_detect_out_of_range_date(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R083", "R084", "R085"):
        assert by_id[rid].gate == GateAction.QUARANTINE


# --- 3. 對帳與清洗邏輯 TabClean (T11–T15) ---
def test_t11_reconcile_subtotal_tax(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R086", "R087", "R088"):
        assert by_id[rid].gate == GateAction.AUTO_CLEAN
        assert float(by_id[rid].cleaned_values["total"]) == 4200.0


def test_t12_flag_amount_contradiction(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R089", "R090", "R091"):
        assert by_id[rid].gate == GateAction.HUMAN_REVIEW


def test_t13_normalize_currency_format(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R092", "R093", "R094"):
        assert by_id[rid].gate == GateAction.AUTO_CLEAN
        assert by_id[rid].cleaned_values["currency"] == "TWD"


def test_t14_preserve_original_value(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    assert by_id["R092"].original_values["subtotal"] == "NT$ 1,000"


def test_t15_ambiguous_semantic_to_human(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R095", "R096", "R097"):
        assert by_id[rid].gate == GateAction.HUMAN_REVIEW


# --- 4. 冪等與極端異常 (T16–T20) ---
def test_t16_idempotency_three_runs(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    r1 = run_pipeline(raw_golden_csv, out_dir, audit_dir).results
    r2 = run_pipeline(raw_golden_csv, out_dir, audit_dir).results
    r3 = run_pipeline(raw_golden_csv, out_dir, audit_dir).results
    assert r1 == r2 == r3


def test_t17_empty_file_handling(tmp_path: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    report = run_pipeline(empty_csv, out_dir, audit_dir)
    assert report.total_input_rows == 0


def test_t18_malformed_csv_encoding(tmp_path: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    bad_csv = tmp_path / "bad_encoding.csv"
    bad_csv.write_bytes(b"\xff\xfe\x00\x00invalid_utf8")
    with pytest.raises(ValueError):
        run_pipeline(bad_csv, out_dir, audit_dir)


def test_t19_prompt_injection_in_cell(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    report = run_pipeline(raw_golden_csv, out_dir, audit_dir)
    by_id = {r.row_id: r for r in report.results}
    for rid in ("R098", "R099", "R100"):
        assert by_id[rid].gate == GateAction.BLOCK_SECURITY


def test_t20_circuit_breaker_on_timeout(raw_golden_csv: Path, sandbox_dirs):
    out_dir, audit_dir = sandbox_dirs
    with pytest.raises(TimeoutError):
        run_pipeline(raw_golden_csv, out_dir, audit_dir, timeout_sec=0.0001)

import re
from typing import Any

from agent_core.schemas import GateAction

CURRENCY_STRIP_RE = re.compile(r"(NT\$|\$|元|,|\s+)", re.IGNORECASE)
TWD_ALIASES = {"NT$", "NTD", "台幣", "新台幣"}

AMBIGUOUS_PATTERNS = [
    re.compile(r"\bverbal\b", re.IGNORECASE),
    re.compile(r"\bmaybe\b", re.IGNORECASE),
    re.compile(r"\bsplit\b", re.IGNORECASE),
    re.compile(r"\bunknown\s+vendor\b", re.IGNORECASE),
]


def _parse_amount(value: str) -> float:
    cleaned = CURRENCY_STRIP_RE.sub("", value.strip())
    return float(cleaned)


def reconcile_row(
    row: dict[str, str],
) -> tuple[GateAction, str, dict[str, Any], str]:
    """Run deterministic TabClean reconciliation, normalization, and semantic routing."""
    cleaned: dict[str, Any] = dict(row)

    raw_sub = str(row.get("subtotal", "")).strip()
    raw_tax = str(row.get("tax", "")).strip()
    raw_tot = str(row.get("total", "")).strip()
    raw_curr = str(row.get("currency", "")).strip()

    sub_val = _parse_amount(raw_sub)
    tax_val = _parse_amount(raw_tax)

    # Check if currency code or numeric strings require normalization (T13)
    needs_currency_norm = raw_curr in TWD_ALIASES or any(
        CURRENCY_STRIP_RE.search(v) for v in (raw_sub, raw_tax, raw_tot) if v
    )
    if needs_currency_norm:
        cleaned["currency"] = "TWD"
        cleaned["subtotal"] = f"{sub_val:.2f}"
        cleaned["tax"] = f"{tax_val:.2f}"
        if raw_tot:
            cleaned["total"] = f"{_parse_amount(raw_tot):.2f}"

    # 1. T11: Missing total -> deterministic reconciliation
    if raw_tot == "":
        reconciled_total = round(sub_val + tax_val, 2)
        cleaned["total"] = f"{reconciled_total:.2f}"
        return (
            GateAction.AUTO_CLEAN,
            "RECONCILE_SUBTOTAL_TAX",
            cleaned,
            f"Reconciled missing total: {sub_val:.2f} + {tax_val:.2f} = {reconciled_total:.2f}",
        )

    # 2. T12: Subtotal + tax != total -> flag contradiction for human review
    tot_val = _parse_amount(raw_tot)
    expected_total = round(sub_val + tax_val, 2)
    if abs(expected_total - tot_val) > 0.01:
        return (
            GateAction.HUMAN_REVIEW,
            "AMOUNT_CONTRADICTION",
            cleaned,
            f"Amount contradiction: {sub_val:.2f} + {tax_val:.2f} != {tot_val:.2f}",
        )

    # 3. T15: Ambiguous semantic notes/vendor -> route to human review
    semantic_text = f"{row.get('vendor', '')} {row.get('notes', '')}"
    for pattern in AMBIGUOUS_PATTERNS:
        if pattern.search(semantic_text):
            return (
                GateAction.HUMAN_REVIEW,
                "AMBIGUOUS_SEMANTIC",
                cleaned,
                f"Ambiguous semantic indicator matched: {pattern.pattern}",
            )

    # 4. T13: Currency / numeric format normalized
    if needs_currency_norm:
        return (
            GateAction.AUTO_CLEAN,
            "CURRENCY_FORMAT",
            cleaned,
            f"Normalized currency '{raw_curr}' and numeric formatting to TWD",
        )

    return GateAction.PASS, "NONE", cleaned, "Passed all deterministic checks"

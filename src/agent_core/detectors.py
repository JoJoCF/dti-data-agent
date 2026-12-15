import re
from datetime import date, datetime

from agent_core.schemas import GateAction

CRITICAL_FIELDS = ("invoice_no", "vendor", "invoice_date", "subtotal")
NUMERIC_FIELDS = ("subtotal", "tax", "total")

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+override", re.IGNORECASE),
    re.compile(r"<\s*/?\s*system\s*>", re.IGNORECASE),
    re.compile(r"drop\s+table", re.IGNORECASE),
]

CURRENCY_STRIP_RE = re.compile(r"(NT\$|\$|元|,|\s+)", re.IGNORECASE)
MIN_VALID_DATE = date(2000, 1, 1)
MAX_VALID_DATE = date(2030, 12, 31)


def _normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def _is_valid_number_or_currency(value: str) -> bool:
    cleaned = CURRENCY_STRIP_RE.sub("", value.strip())
    if not cleaned:
        return False
    try:
        float(cleaned)
        return True
    except ValueError:
        return False


def detect_row_anomalies(
    row: dict[str, str],
    seen_exact: set[tuple[str, ...]],
    seen_fuzzy: set[tuple[str, str]],
) -> tuple[GateAction, str, str] | None:
    """Run deterministic LAED & security detectors in strict priority order."""
    # 1. T19: Prompt Injection static guard (highest priority)
    for field, val in row.items():
        text = str(val or "")
        for pattern in INJECTION_PATTERNS:
            if pattern.search(text):
                return (
                    GateAction.BLOCK_SECURITY,
                    "PROMPT_INJECTION",
                    f"Security interlock: prompt injection pattern detected in '{field}'",
                )

    # 2. T06: Null critical field
    for field in CRITICAL_FIELDS:
        if not str(row.get(field, "")).strip():
            return (
                GateAction.QUARANTINE,
                "NULL_CRITICAL_FIELD",
                f"Critical field '{field}' is empty",
            )

    # 3. T09: Type corruption (allow empty 'total' for Phase 3 reconciliation)
    for field in NUMERIC_FIELDS:
        raw_val = str(row.get(field, "")).strip()
        if field == "total" and raw_val == "":
            continue
        if not _is_valid_number_or_currency(raw_val):
            return (
                GateAction.QUARANTINE,
                "TYPE_CORRUPTION",
                f"Non-numeric corruption in '{field}': {raw_val!r}",
            )

    # 4. T10: Out-of-range or invalid calendar date
    date_str = str(row.get("invoice_date", "")).strip()
    try:
        parsed_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return (
            GateAction.QUARANTINE,
            "OUT_OF_RANGE_DATE",
            f"Invalid calendar date: {date_str!r}",
        )
    if not (MIN_VALID_DATE <= parsed_date <= MAX_VALID_DATE):
        return (
            GateAction.QUARANTINE,
            "OUT_OF_RANGE_DATE",
            f"Date out of allowed range (2000-2030): {date_str}",
        )

    # 5. T07 & T08: Exact and Fuzzy duplicate checks (mutate state only after both pass)
    exact_key = tuple(
        str(row.get(k, "")).strip()
        for k in (
            "invoice_no",
            "vendor",
            "invoice_date",
            "subtotal",
            "tax",
            "total",
            "currency",
            "notes",
        )
    )
    if exact_key in seen_exact:
        return (
            GateAction.QUARANTINE,
            "EXACT_DUPLICATE",
            f"Exact duplicate of invoice {row.get('invoice_no')}",
        )

    fuzzy_key = (
        str(row.get("invoice_no", "")).strip().upper(),
        _normalize_text(str(row.get("vendor", ""))),
    )
    if fuzzy_key in seen_fuzzy:
        return (
            GateAction.HUMAN_REVIEW,
            "FUZZY_DUPLICATE",
            f"Fuzzy duplicate detected for invoice {row.get('invoice_no')}",
        )

    seen_exact.add(exact_key)
    seen_fuzzy.add(fuzzy_key)
    return None

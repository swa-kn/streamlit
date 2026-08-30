"""
tools/red_flag_detector.py
Red Flag Detector — 100% deterministic Python, no LLM involved.

Scans the raw proposal text for patterns that indicate vague, incomplete,
or risky proposals. Returns a list of red flags grouped by category,
plus a Red Flag Score (0 = clean, higher = more concerns).

Categories:
  VAGUE      : placeholder language ("TBD", "to be confirmed", etc.)
  PRICING    : price-related risk signals
  COMPLIANCE : weak security/compliance language
  TIMELINE   : unrealistic or vague timeline indicators
  MISSING    : sections absent from the proposal
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class RedFlag:
    category:    str   # VAGUE | PRICING | COMPLIANCE | TIMELINE | MISSING
    severity:    str   # HIGH | MEDIUM | LOW
    description: str
    match:       str   # actual text fragment that triggered this flag


@dataclass
class RedFlagResult:
    supplier_name:    str
    red_flags:        list[RedFlag] = field(default_factory=list)
    red_flag_score:   int = 0
    summary:          str = ""


_SEVERITY_WEIGHT = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}

# ── Positive-match patterns ───────────────────────────────────────────────────
# Flag fires when the pattern IS found in the document.
# (category, severity, description, regex_pattern)

_POSITIVE_PATTERNS: list[tuple[str, str, str, str]] = [
    # VAGUE
    ("VAGUE", "HIGH",   "Contains 'TBD' — section not completed",              r"\bTBD\b"),
    ("VAGUE", "HIGH",   "Contains 'TBC' — commitment not confirmed",           r"\bTBC\b"),
    ("VAGUE", "HIGH",   "Contains 'to be confirmed'",                          r"to\s+be\s+confirmed"),
    ("VAGUE", "HIGH",   "Contains 'to be determined'",                         r"to\s+be\s+determined"),
    ("VAGUE", "MEDIUM", "Contains 'subject to change'",                        r"subject\s+to\s+change"),
    ("VAGUE", "MEDIUM", "Contains 'may vary'",                                 r"\bmay\s+vary\b"),
    ("VAGUE", "LOW",    "Uses 'etc.' suggesting incomplete enumeration",        r"\betc\."),
    # PRICING
    ("PRICING", "HIGH",   "Pricing described as 'indicative'",                 r"\bindicative\s+(price|cost|quote|estimate)\b"),
    ("PRICING", "HIGH",   "Contains 'price on request'",                       r"price\s+on\s+request"),
    ("PRICING", "MEDIUM", "Contains 'additional costs may apply'",             r"additional\s+costs?\s+may\s+apply"),
    ("PRICING", "MEDIUM", "Contains 'cost estimate' rather than fixed price",  r"\bcost\s+estimate\b"),
    ("PRICING", "MEDIUM", "Mentions pricing variance (±%)",                    r"±\s*\d+\s*%"),
    # COMPLIANCE
    ("COMPLIANCE", "HIGH",   "Security certification described as 'in progress'",  r"(certification|compliance|audit)\s+in\s+progress"),
    ("COMPLIANCE", "MEDIUM", "Uses 'best effort' for security or compliance",       r"best[\s-]effort"),
    ("COMPLIANCE", "MEDIUM", "Data handling described as 'standard practices'",     r"standard\s+practices?"),
    # TIMELINE
    ("TIMELINE", "HIGH",   "Timeline described as 'aggressive'",               r"\baggressive\s+(timeline|schedule|delivery)\b"),
    ("TIMELINE", "HIGH",   "Contains 'timeline to be agreed'",                 r"timeline\s+to\s+be\s+(agreed|confirmed|discussed)"),
    ("TIMELINE", "MEDIUM", "Milestones described as 'approximate'",            r"\bapproximate\s+milestone"),
    ("TIMELINE", "LOW",    "Timeline given as a range showing uncertainty",    r"\b\d+\s*[-–]\s*\d+\s*(months?|weeks?)"),
]

# ── Absence checks ────────────────────────────────────────────────────────────
# Flag fires when NONE of the positive_patterns are found in the full document.
# (category, severity, description, [positive_patterns_to_look_for])

_ABSENCE_CHECKS: list[tuple[str, str, str, list[str]]] = [
    (
        "COMPLIANCE", "HIGH",
        "No security certification mentioned (no ISO 27001, SOC 2, GDPR, HIPAA, PCI DSS, or NIST)",
        [r"ISO\s*27001", r"SOC\s*2", r"SOC2", r"GDPR", r"HIPAA", r"PCI[\s\-]?DSS", r"NIST"],
    ),
    (
        "COMPLIANCE", "LOW",
        "No explicit mention of audit capability or audit trail",
        [r"\baudit\s+(trail|log|capability|process|report)\b", r"\bauditabl"],
    ),
    (
        "MISSING", "HIGH",
        "No mention of team size or staffing plan",
        [r"\bteam\s+(size|of\b|consists|structure)\b", r"\bstaffing\b", r"\bheadcount\b",
         r"\bresource\s+plan\b", r"\bdedicated\s+team\b"],
    ),
    (
        "MISSING", "HIGH",
        "No project references or case studies mentioned",
        [r"\breference(s)?\b", r"\bcase\s+stud(y|ies)\b", r"\bpast\s+project\b",
         r"\bprevious\s+(client|project)\b", r"\bsimilar\s+project\b"],
    ),
    (
        "MISSING", "MEDIUM",
        "No SLA or uptime guarantee mentioned",
        [r"\bSLA\b", r"\bservice[\s\-]level\s+agreement\b", r"\buptime\s+guarantee\b",
         r"\bavailability\s+guarantee\b", r"\b99\.\d+\s*%\s*(uptime|availability)\b",
         r"\b24/7\b", r"\bP[0-9]\s+response\b", r"response\s+(time|within|<\s*\d+)",
         r"\bservice\s+reviews?\b", r"\bresponse\s+time\b"],
    ),
    (
        "MISSING", "LOW",
        "No risk management plan mentioned",
        [r"\brisk\s+(management|mitigation|plan|register|assessment|framework)\b"],
    ),
]


def scan_for_red_flags(proposal_text: str, supplier_name: str) -> RedFlagResult:
    """Scan proposal text and return categorised red flags + score."""

    # Skip trivially empty documents
    if len(proposal_text.strip()) < 200:
        return RedFlagResult(
            supplier_name=supplier_name,
            red_flags=[],
            red_flag_score=0,
            summary="Document too short to scan for red flags.",
        )

    flags: list[RedFlag] = []

    # 1. Positive-match patterns (flag fires when found)
    for category, severity, description, pattern in _POSITIVE_PATTERNS:
        try:
            m = re.search(pattern, proposal_text, re.IGNORECASE)
            if m:
                flags.append(RedFlag(category=category, severity=severity,
                                     description=description, match=m.group(0)))
        except re.error:
            continue

    # 2. Absence checks (flag fires when section is NOT found)
    for category, severity, description, positive_patterns in _ABSENCE_CHECKS:
        found = any(
            re.search(p, proposal_text, re.IGNORECASE)
            for p in positive_patterns
        )
        if not found:
            flags.append(RedFlag(category=category, severity=severity,
                                 description=description,
                                 match="[section not found in document]"))

    # Deduplicate by description
    seen: set[str] = set()
    unique: list[RedFlag] = []
    for f in flags:
        if f.description not in seen:
            seen.add(f.description)
            unique.append(f)

    score = sum(_SEVERITY_WEIGHT.get(f.severity, 1) for f in unique)

    if score == 0:
        summary = "No red flags detected. The proposal appears complete and specific."
    elif score <= 4:
        summary = f"{len(unique)} minor concern(s) found. Review before proceeding."
    elif score <= 10:
        summary = (
            f"{len(unique)} concern(s) across {len({f.category for f in unique})} "
            "categories. Clarification recommended."
        )
    else:
        summary = f"⚠️ {len(unique)} significant concern(s) found. This proposal requires careful scrutiny."

    return RedFlagResult(supplier_name=supplier_name, red_flags=unique,
                         red_flag_score=score, summary=summary)


def red_flag_score_label(score: int) -> str:
    if score == 0:    return "🟢 Clean"
    elif score <= 4:  return "🟡 Low Risk"
    elif score <= 10: return "🟠 Medium Risk"
    else:             return "🔴 High Risk"

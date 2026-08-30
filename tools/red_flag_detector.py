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

# (category, severity, description, regex_pattern)
_PATTERNS: list[tuple[str, str, str, str]] = [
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
    # MISSING sections (negative lookahead on full document)
    ("MISSING", "HIGH",   "No project references or case studies mentioned",
     r"^(?!.*(reference|case\s+stud|past\s+project|previous\s+(client|project))).*$"),
    ("MISSING", "HIGH",   "No team size or staffing information",
     r"^(?!.*(team\s+(size|of|consists|structure)|staff|headcount|resource\s+plan)).*$"),
    ("MISSING", "MEDIUM", "No SLA or uptime guarantee mentioned",
     r"^(?!.*(SLA|service.level\s+agreement|uptime|availability\s+guarantee)).*$"),
    ("MISSING", "LOW",    "No risk management plan mentioned",
     r"^(?!.*(risk\s+(management|mitigation|plan|register|assessment))).*$"),
]


def scan_for_red_flags(proposal_text: str, supplier_name: str) -> RedFlagResult:
    """Scan proposal text and return categorised red flags + score."""
    flags: list[RedFlag] = []
    re_flags = re.IGNORECASE | re.DOTALL | re.MULTILINE

    for category, severity, description, pattern in _PATTERNS:
        try:
            if re.search(pattern, proposal_text, re_flags):
                # Skip negative patterns on very short documents
                if pattern.startswith("^(?!") and len(proposal_text.strip()) < 200:
                    continue
                if not pattern.startswith("^(?!"):
                    m = re.search(pattern, proposal_text, re.IGNORECASE)
                    matched = m.group(0) if m else pattern
                else:
                    matched = "[section not found in document]"
                flags.append(RedFlag(category=category, severity=severity,
                                     description=description, match=matched))
        except re.error:
            continue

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
        summary = f"{len(unique)} concern(s) across {len({f.category for f in unique})} categories. Clarification recommended."
    else:
        summary = f"⚠️ {len(unique)} significant concern(s) found. This proposal requires careful scrutiny."

    return RedFlagResult(supplier_name=supplier_name, red_flags=unique,
                         red_flag_score=score, summary=summary)


def red_flag_score_label(score: int) -> str:
    if score == 0:   return "🟢 Clean"
    elif score <= 4: return "🟡 Low Risk"
    elif score <= 10:return "🟠 Medium Risk"
    else:            return "🔴 High Risk"

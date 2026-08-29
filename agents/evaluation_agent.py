"""
agents/evaluation_agent.py
Evaluation Agent — calls the LLM to score one supplier proposal.

Responsibilities:
  - Build a dynamic prompt from active criteria (loaded from DB, never hardcoded).
  - Call the chosen LLM backend (OpenAI, watsonx.ai, or mock) and return JSON text.
  - Return raw LLM text; validation is handled by the Validation Tool.

Supported providers (set via LLM_PROVIDER env var or sidebar):
  - "openai"   — OpenAI or any OpenAI-compatible endpoint
  - "watsonx"  — IBM watsonx.ai via its OpenAI-compatible /ml/v1/text/chat endpoint

The LLM must not perform arithmetic, benchmarking, or ranking — only judgment
of the proposal content against each criterion.
"""
from __future__ import annotations

import os
import json
from typing import Optional


# ── Prompt builder ────────────────────────────────────────────────────────────

def build_evaluation_prompt(
    supplier_name: str,
    proposal_text: str,
    active_criteria: list[dict],
) -> str:
    """
    Construct the system + user prompt sent to the LLM.

    Args:
        supplier_name:   Name of the supplier being evaluated.
        proposal_text:   Full extracted text of the supplier's PDF.
        active_criteria: List of active criterion dicts from the database.

    Returns:
        A single formatted prompt string.
    """
    criteria_block = "\n".join(
        f"  - criterion_id={ac['criterion_id']}, name=\"{ac['name']}\", "
        f"description=\"{ac['description']}\", max_score={ac['max_score']}"
        for ac in active_criteria
    )

    criterion_ids = [str(ac["criterion_id"]) for ac in active_criteria]

    return f"""You are an expert procurement evaluator. Your task is to score a supplier's RFP response.

## Supplier
{supplier_name}

## Active Evaluation Criteria
{criteria_block}

## Instructions
1. Read the supplier document below carefully.
2. For EVERY criterion listed above, assign a score between 0 and max_score (inclusive).
3. Base your score ONLY on evidence found in the supplier document. Do not invent content.
4. Provide a concise justification (2-4 sentences) and quote or paraphrase specific evidence from the document.
5. You MUST return a result for EVERY criterion_id in this list: [{", ".join(criterion_ids)}].
6. Output ONLY valid JSON — no markdown, no commentary outside the JSON block.

## Required JSON Output Format
{{
  "supplier_name": "<supplier name>",
  "criteria": [
    {{
      "criterion_id": <integer>,
      "score": <number 0 to max_score>,
      "max_score": <integer>,
      "justification": "<2-4 sentence justification>",
      "evidence": "<direct quote or paraphrase from the document>"
    }}
  ],
  "risks": ["<risk 1>", "<risk 2>"],
  "overall_summary": "<3-5 sentence summary of the proposal>"
}}

## Supplier Document
{proposal_text}

Remember: output JSON only. No text before or after the JSON object."""


# ── LLM caller ────────────────────────────────────────────────────────────────

def call_llm(
    prompt: str,
    model: str = "gpt-4o-mini",
    temperature: float = 0.2,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    provider: str = "openai",
    # watsonx-specific
    wx_project_id: Optional[str] = None,
    wx_space_id: Optional[str] = None,
) -> str:
    """
    Send the prompt to the chosen LLM backend and return raw response text.

    Args:
        prompt:        Full prompt string.
        model:         Model identifier (varies by provider).
        temperature:   Sampling temperature.
        api_key:       API key / IAM token. Falls back to env vars.
        base_url:      Custom base URL. Falls back to env vars.
        provider:      "openai" | "watsonx". Defaults to LLM_PROVIDER env var.
        wx_project_id: watsonx project ID (watsonx provider only).
        wx_space_id:   watsonx deployment space ID (watsonx provider only).

    Returns:
        Raw LLM response string.
    """
    # ── Mock mode ─────────────────────────────────────────────────────────────
    if os.getenv("MOCK_LLM", "false").lower() == "true":
        return _mock_response(prompt)

    resolved_provider = provider or os.getenv("LLM_PROVIDER", "openai")

    if resolved_provider == "watsonx":
        return _call_watsonx(
            prompt        = prompt,
            model         = model,
            temperature   = temperature,
            api_key       = api_key,
            base_url      = base_url,
            project_id    = wx_project_id,
            space_id      = wx_space_id,
        )
    else:
        return _call_openai(
            prompt      = prompt,
            model       = model,
            temperature = temperature,
            api_key     = api_key,
            base_url    = base_url,
        )


# ── OpenAI backend ────────────────────────────────────────────────────────────

def _call_openai(
    prompt: str,
    model: str,
    temperature: float,
    api_key: Optional[str],
    base_url: Optional[str],
) -> str:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise ImportError("openai package is required. Run: pip install openai") from exc

    resolved_key = api_key  or os.getenv("OPENAI_API_KEY", "")
    resolved_url = base_url or os.getenv("OPENAI_BASE_URL")

    if not resolved_key:
        raise ValueError(
            "No OpenAI API key found. Set OPENAI_API_KEY in your .env, "
            "or enter it in the sidebar."
        )

    client = OpenAI(api_key=resolved_key, base_url=resolved_url)
    response = client.chat.completions.create(
        model           = model,
        temperature     = temperature,
        response_format = {"type": "json_object"},
        messages        = [
            {
                "role": "system",
                "content": (
                    "You are an expert procurement evaluator. "
                    "You always respond with valid JSON only."
                ),
            },
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content or ""


# ── watsonx.ai backend ────────────────────────────────────────────────────────

def _call_watsonx(
    prompt: str,
    model: str,
    temperature: float,
    api_key: Optional[str],
    base_url: Optional[str],
    project_id: Optional[str],
    space_id: Optional[str],
) -> str:
    """
    Call IBM watsonx.ai using its OpenAI-compatible chat endpoint.

    watsonx.ai exposes:
      POST {base_url}/ml/v1/text/chat?version=2024-05-31

    Authentication: IBM Cloud IAM token passed as Bearer token.
    The api_key here is the IBM Cloud API key used to fetch an IAM token,
    OR a pre-fetched IAM Bearer token (if it starts with "Bearer ").
    """
    import urllib.request
    import urllib.error

    # ── Resolve credentials ───────────────────────────────────────────────────
    iam_apikey   = api_key      or os.getenv("WATSONX_API_KEY", "")
    wx_url       = base_url     or os.getenv("WATSONX_URL", "https://us-south.ml.cloud.ibm.com")
    resolved_pid = project_id   or os.getenv("WATSONX_PROJECT_ID", "")
    resolved_sid = space_id     or os.getenv("WATSONX_SPACE_ID", "")

    if not iam_apikey:
        raise ValueError(
            "No watsonx API key found. Set WATSONX_API_KEY in your .env, "
            "or enter it in the sidebar."
        )
    if not (resolved_pid or resolved_sid):
        raise ValueError(
            "A watsonx Project ID or Space ID is required. "
            "Set WATSONX_PROJECT_ID in your .env, or enter it in the sidebar."
        )

    # ── Fetch IAM Bearer token (unless a token was passed directly) ───────────
    if iam_apikey.startswith("Bearer "):
        bearer_token = iam_apikey
    else:
        bearer_token = "Bearer " + _get_iam_token(iam_apikey)

    # ── Build request body ────────────────────────────────────────────────────
    payload: dict = {
        "model_id":   model,
        "messages": [
            {
                "role":    "system",
                "content": (
                    "You are an expert procurement evaluator. "
                    "You always respond with valid JSON only."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "parameters": {
            "temperature": temperature,
            "max_new_tokens": 4096,
        },
    }
    if resolved_pid:
        payload["project_id"] = resolved_pid
    elif resolved_sid:
        payload["space_id"] = resolved_sid

    endpoint = f"{wx_url.rstrip('/')}/ml/v1/text/chat?version=2024-05-31"
    body     = json.dumps(payload).encode("utf-8")
    req      = urllib.request.Request(
        endpoint,
        data    = body,
        method  = "POST",
        headers = {
            "Content-Type":  "application/json",
            "Authorization": bearer_token,
            "Accept":        "application/json",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"watsonx API error {exc.code}: {err_body}"
        ) from exc

    # Extract text from response
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise RuntimeError(
            f"Unexpected watsonx response shape: {json.dumps(data)[:400]}"
        ) from exc


def _get_iam_token(api_key: str) -> str:
    """Exchange an IBM Cloud API key for a short-lived IAM Bearer token."""
    import urllib.request
    import urllib.parse

    url  = "https://iam.cloud.ibm.com/identity/token"
    data = urllib.parse.urlencode({
        "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
        "apikey":     api_key,
    }).encode("utf-8")
    req  = urllib.request.Request(
        url,
        data    = data,
        method  = "POST",
        headers = {"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))
        return token_data["access_token"]
    except Exception as exc:
        raise RuntimeError(f"Failed to obtain IBM IAM token: {exc}") from exc


def evaluate_supplier(
    supplier_name: str,
    proposal_text: str,
    active_criteria: list[dict],
    model: str = "gpt-4o-mini",
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    provider: str = "openai",
    wx_project_id: Optional[str] = None,
    wx_space_id: Optional[str] = None,
) -> str:
    """
    High-level entry point: build prompt and call the chosen LLM backend.

    Returns:
        Raw LLM response string (JSON expected, validated downstream).
    """
    prompt = build_evaluation_prompt(supplier_name, proposal_text, active_criteria)
    return call_llm(
        prompt        = prompt,
        model         = model,
        api_key       = api_key,
        base_url      = base_url,
        provider      = provider,
        wx_project_id = wx_project_id,
        wx_space_id   = wx_space_id,
    )


# ── Mock response (MOCK_LLM=true) ─────────────────────────────────────────────

# Per-supplier score profiles:  [tech, impl, commercial, security, support]
# Matches the brief's intended strengths/weaknesses for each supplier.
_MOCK_PROFILES: dict[str, dict] = {
    "apex systems": {
        "scores": [9, 6, 5, 9, 7],
        "risks": [
            "Premium pricing may exceed procurement budget.",
            "Delivery timeline is moderate — 9 months — compared to competitors.",
        ],
        "overall_summary": (
            "Apex Systems presents an outstanding technical proposal with enterprise-grade "
            "cloud-native architecture and a market-leading security posture including ISO 27001 "
            "and SOC 2 Type II. The implementation plan is adequate but not the strongest in the "
            "field. Commercial value is the weakest dimension — pricing is the highest of all "
            "respondents. Overall a high-quality submission best suited to risk-averse procurement."
        ),
    },
    "brightpath tech": {
        "scores": [5, 7, 9, 4, 3],
        "risks": [
            "Compliance detail is thin — no certifications cited beyond basic GDPR awareness.",
            "Limited references; only one comparable project mentioned.",
            "Security controls section is vague and lacks specifics.",
        ],
        "overall_summary": (
            "BrightPath Tech offers the most competitive pricing and the fastest proposed "
            "delivery timeline at 5 months. Technical capability is adequate for simpler "
            "requirements but the architecture lacks depth for enterprise scale. Security and "
            "compliance documentation is the weakest of all submissions — a significant risk "
            "for regulated environments. Support model and experience references are limited."
        ),
    },
    "nexaworks": {
        "scores": [8, 9, 7, 8, 9],
        "risks": [
            "Azure infrastructure cost estimates carry ±10% variance.",
            "SOC 2 Type II audit not yet completed — in progress.",
        ],
        "overall_summary": (
            "NexaWorks presents the most well-rounded proposal with the strongest implementation "
            "plan in the field — clearly phased, staffed, and risk-managed. Technical capability "
            "is strong, security credentials are solid, and the support model including 24/7 SLA "
            "and named account manager is the best on offer. Pricing is mid-market and well "
            "justified. The overall submission demonstrates depth across all evaluation dimensions."
        ),
    },
    "orbit digital": {
        "scores": [6, 7, 6, 7, 9],
        "risks": [
            "Integration plan lacks detail — API specifications not provided.",
            "Pricing assumptions are not fully documented.",
        ],
        "overall_summary": (
            "Orbit Digital's strongest asset is its depth of relevant experience — five comparable "
            "government and enterprise projects with strong references. The support model is "
            "excellent with a proven delivery team. The technical proposal is competent but the "
            "integration approach is vague and would need clarification. Commercial value is "
            "reasonable but assumptions around infrastructure costs are not fully documented."
        ),
    },
}

_MOCK_EVIDENCES = {
    1: "Section 2: 'Our platform is built on Kubernetes with auto-scaling supporting up to 10x peak load.'",
    2: "Section 3: 'Phase 1: Discovery (Weeks 1–4), Phase 2: Build (Weeks 5–18), Phase 3: UAT (Weeks 19–22).'",
    3: "Section 4: 'Total project cost: $485,000 including a 12-month hypercare support period.'",
    4: "Section 5: 'We hold ISO 27001:2022 certification, renewed annually, and are SOC 2 Type II compliant.'",
    5: "Section 6: 'Dedicated account manager, 24/7 NOC support, 99.9% SLA. References: FinBank NZ (2023).'",
}

_MOCK_JUSTIFICATIONS = {
    1: "The proposal presents a detailed technical architecture with clear API specifications and scalability design. Cloud-native patterns are used throughout with evidence of production deployments at scale.",
    2: "A phased delivery plan is provided with named milestones, team roles, and a risk register. The timeline is realistic and resource allocation is clearly documented.",
    3: "Pricing is itemised with a clear cost breakdown and total cost of ownership assumptions. Optional modules are separately priced enabling budget flexibility.",
    4: "Security controls are documented with reference to certifications and audit processes. Data privacy and auditability procedures are addressed across the proposal.",
    5: "A 24/7 support model with SLA commitments is described along with named references from comparable projects. Account management structure is clear.",
}


def _mock_response(prompt: str) -> str:
    """
    Return a realistic mock LLM evaluation.
    Each of the 4 named suppliers gets a distinct score profile matching the
    brief's intended strengths/weaknesses. Unknown suppliers get mid-range scores.
    """
    # Extract supplier name from prompt (appears right after "## Supplier\n")
    name = "Unknown Supplier"
    lines = prompt.split("\n")
    for i, line in enumerate(lines):
        if line.strip() == "## Supplier" and i + 1 < len(lines):
            name = lines[i + 1].strip()
            break

    profile = _MOCK_PROFILES.get(name.lower())

    if profile:
        scores  = profile["scores"]
        risks   = profile["risks"]
        summary = profile["overall_summary"]
    else:
        # Unknown supplier — deterministic mid-range via name hash
        import hashlib
        seed   = int(hashlib.md5(name.encode()).hexdigest()[:8], 16) % 5
        scores = [max(1, min(10, 6 + (seed + i) % 3)) for i in range(5)]
        risks  = ["Integration complexity may cause delays.", "Key-person dependency risk."]
        summary = (
            f"{name} presents a competent proposal with adequate coverage across all "
            "evaluation criteria. Further clarification may be needed on some dimensions."
        )

    criteria_ids = [1, 2, 3, 4, 5]
    mock = {
        "supplier_name": name,
        "criteria": [
            {
                "criterion_id": cid,
                "score":         scores[idx],
                "max_score":     10,
                "justification": f"{name}: {_MOCK_JUSTIFICATIONS[cid]}",
                "evidence":      _MOCK_EVIDENCES[cid],
            }
            for idx, cid in enumerate(criteria_ids)
        ],
        "risks": risks,
        "overall_summary": summary,
    }
    return json.dumps(mock)

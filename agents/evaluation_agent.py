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

def _mock_response(prompt: str) -> str:
    """
    Return a plausible mock LLM evaluation for testing.
    Scores vary slightly based on supplier name hash to produce realistic spread.
    """
    import hashlib

    # Extract supplier name from prompt
    name = "Unknown Supplier"
    for line in prompt.split("\n"):
        if line.strip() and not line.startswith("#") and not line.startswith("{"):
            candidate = line.strip()
            if len(candidate) < 60 and candidate:
                name = candidate
                break

    seed = int(hashlib.md5(name.encode()).hexdigest()[:8], 16) % 100

    # Generate deterministic but varied scores
    def score(base: int) -> int:
        return max(1, min(10, base + (seed % 3)))

    mock = {
        "supplier_name": name,
        "criteria": [
            {
                "criterion_id": 1,
                "score": score(7),
                "max_score": 10,
                "justification": (
                    f"{name} presents a detailed technical architecture leveraging "
                    "microservices and cloud-native patterns. The integration approach "
                    "is well-documented with API specifications. Scalability is addressed "
                    "via horizontal pod autoscaling."
                ),
                "evidence": "Section 2: 'Our platform is built on Kubernetes with auto-scaling "
                            "capabilities supporting up to 10x peak load.'",
            },
            {
                "criterion_id": 2,
                "score": score(6),
                "max_score": 10,
                "justification": (
                    f"{name} provides a phased implementation timeline of 6 months "
                    "with clearly defined milestones. The team structure is outlined "
                    "with named roles. Risk mitigation plans are present but lack detail."
                ),
                "evidence": "Section 3: 'Phase 1: Discovery (Weeks 1-4), Phase 2: Build (Weeks 5-18).'",
            },
            {
                "criterion_id": 3,
                "score": score(6),
                "max_score": 10,
                "justification": (
                    f"{name} offers competitive pricing with a detailed cost breakdown. "
                    "Total cost of ownership assumptions are stated. Optional modules "
                    "are separately priced."
                ),
                "evidence": "Section 4: 'Total project cost: $485,000 including 12-month support.'",
            },
            {
                "criterion_id": 4,
                "score": score(7),
                "max_score": 10,
                "justification": (
                    f"{name} demonstrates ISO 27001 certification and GDPR compliance "
                    "processes. Security controls are described. Audit logging is mentioned."
                ),
                "evidence": "Section 5: 'We hold ISO 27001:2022 certification renewed annually.'",
            },
            {
                "criterion_id": 5,
                "score": score(7),
                "max_score": 10,
                "justification": (
                    f"{name} offers 24/7 support with a dedicated account manager. "
                    "Three comparable project references are provided. SLA of 99.9% uptime."
                ),
                "evidence": "Section 6: 'References: City of Auckland (2022), FinBank NZ (2023).'",
            },
        ],
        "risks": [
            "Integration complexity may cause delays in Phase 2.",
            "Key-person dependency on lead architect.",
        ],
        "overall_summary": (
            f"{name} presents a competent proposal with strong technical foundations "
            "and clear pricing. Implementation planning is adequate. Security credentials "
            "are well-established. Support model is robust. The proposal would benefit "
            "from deeper detail on compliance evidence."
        ),
    }
    return json.dumps(mock)

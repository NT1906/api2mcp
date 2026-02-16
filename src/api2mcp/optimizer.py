"""Description optimizer — transforms verbose API docs into agent-friendly descriptions."""

from __future__ import annotations

import re
from typing import Any

from api2mcp.config import EndpointInfo, MCPComponentType, SpecAnalysis

# Maximum description length for MCP tool descriptions
MAX_DESCRIPTION_LENGTH = 200
MAX_PARAM_DESCRIPTION_LENGTH = 100


def optimize_descriptions(analysis: SpecAnalysis, use_llm: bool = False, **kwargs: Any) -> SpecAnalysis:
    """Optimize all endpoint descriptions for agent consumption.

    Sets `optimized_description` on each endpoint.

    Args:
        analysis: The spec analysis with parsed endpoints.
        use_llm: If True, use LLM to rewrite descriptions (requires openai).
        **kwargs: Additional args for LLM mode (api_key, model).
    """
    if use_llm:
        return _optimize_with_llm(analysis, **kwargs)
    return _optimize_with_heuristics(analysis)


def _optimize_with_heuristics(analysis: SpecAnalysis) -> SpecAnalysis:
    """Use heuristic rules to clean up and optimize descriptions."""
    for endpoint in analysis.endpoints:
        if endpoint.mcp_type == MCPComponentType.EXCLUDE:
            continue

        raw = endpoint.summary or endpoint.description or ""
        optimized = _clean_description(raw, endpoint)
        endpoint.optimized_description = optimized

    return analysis


def _clean_description(raw: str, endpoint: EndpointInfo) -> str:
    """Clean and optimize a single description string."""
    if not raw:
        return _generate_fallback_description(endpoint)

    desc = raw

    # 1. Strip HTML tags
    desc = re.sub(r"<[^>]+>", "", desc)

    # 2. Strip markdown formatting (bold, italic, links)
    desc = re.sub(r"\*\*(.+?)\*\*", r"\1", desc)
    desc = re.sub(r"\*(.+?)\*", r"\1", desc)
    desc = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", desc)

    # 3. Remove implementation details
    impl_phrases = [
        r"This endpoint\s+",
        r"This API\s+",
        r"This method\s+",
        r"This resource\s+",
        r"This operation\s+",
        r"Note:\s*",
        r"Important:\s*",
        r"Warning:\s*",
        r"Deprecated[.!:]\s*",
        r"See also:?\s*.*$",
        r"For more information,?\s*.*$",
        r"Refer to\s+.*$",
    ]
    for phrase in impl_phrases:
        desc = re.sub(phrase, "", desc, flags=re.IGNORECASE | re.MULTILINE)

    # 4. Collapse whitespace
    desc = re.sub(r"\s+", " ", desc).strip()

    # 5. Ensure it starts with an action verb if it's a tool
    if endpoint.mcp_type == MCPComponentType.TOOL:
        desc = _ensure_action_verb(desc, endpoint)

    # 6. Truncate to max length
    if len(desc) > MAX_DESCRIPTION_LENGTH:
        desc = desc[:MAX_DESCRIPTION_LENGTH - 3].rsplit(" ", 1)[0] + "..."

    # 7. Ensure ends with period
    if desc and not desc.endswith((".", "!", "?")):
        desc += "."

    return desc or _generate_fallback_description(endpoint)


def _ensure_action_verb(desc: str, endpoint: EndpointInfo) -> str:
    """Ensure tool descriptions start with an action verb."""
    action_verbs = {
        "post": ["Create", "Add", "Submit", "Send", "Upload"],
        "put": ["Update", "Replace", "Set"],
        "patch": ["Update", "Modify", "Patch"],
        "delete": ["Delete", "Remove", "Destroy"],
        "get": ["Get", "Retrieve", "Fetch", "List", "Search"],
    }

    # Check if it already starts with a verb-like word
    first_word = desc.split()[0] if desc else ""
    if first_word and first_word[0].isupper() and first_word.endswith(("s", "e", "d", "t")):
        return desc

    # Prepend an appropriate action verb
    method_verbs = action_verbs.get(endpoint.method, ["Perform"])
    verb = method_verbs[0]

    # Pick verb based on path hints
    path_lower = endpoint.path.lower()
    if "search" in path_lower or "find" in path_lower or "query" in path_lower:
        verb = "Search"
    elif "list" in path_lower or path_lower.endswith("s"):
        verb = "List" if endpoint.method == "get" else verb
    elif "upload" in path_lower:
        verb = "Upload"

    if desc:
        # Lowercase the first char of existing desc
        desc = desc[0].lower() + desc[1:]
        return f"{verb} {desc}"
    return f"{verb} via {endpoint.path}"


def _generate_fallback_description(endpoint: EndpointInfo) -> str:
    """Generate a description when none exists in the spec."""
    method_actions = {
        "get": "Retrieve",
        "post": "Create",
        "put": "Update",
        "patch": "Partially update",
        "delete": "Delete",
        "head": "Check",
        "options": "Get options for",
    }

    action = method_actions.get(endpoint.method, "Access")

    # Extract resource name from path
    parts = endpoint.path.strip("/").split("/")
    # Filter out path params
    resource_parts = [p for p in parts if not p.startswith("{")]
    resource = resource_parts[-1] if resource_parts else "resource"

    # Singularize for single-resource operations
    has_id_param = any(p.startswith("{") for p in parts)
    if has_id_param and resource.endswith("s") and len(resource) > 2:
        resource = resource[:-1]

    return f"{action} {resource.replace('_', ' ').replace('-', ' ')}."


def _optimize_with_llm(analysis: SpecAnalysis, **kwargs: Any) -> SpecAnalysis:
    """Use an LLM to rewrite descriptions for agent consumption."""
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError(
            "LLM optimization requires the 'openai' package. "
            "Install it with: pip install 'api2mcp[llm]'"
        )

    api_key = kwargs.get("api_key")
    model = kwargs.get("model", "gpt-4o-mini")
    client = OpenAI(api_key=api_key)

    # Batch endpoints for efficiency
    endpoints_to_optimize = [
        e for e in analysis.endpoints
        if e.mcp_type != MCPComponentType.EXCLUDE
    ]

    # Process in batches of 20
    batch_size = 20
    for i in range(0, len(endpoints_to_optimize), batch_size):
        batch = endpoints_to_optimize[i : i + batch_size]
        _optimize_batch_with_llm(client, model, batch)

    return analysis


def _optimize_batch_with_llm(client: Any, model: str, endpoints: list[EndpointInfo]) -> None:
    """Optimize a batch of endpoint descriptions using an LLM."""
    # Build the prompt
    endpoint_data = []
    for idx, ep in enumerate(endpoints):
        endpoint_data.append(
            f"{idx}. [{ep.method.upper()}] {ep.path}\n"
            f"   Summary: {ep.summary or 'N/A'}\n"
            f"   Description: {ep.description or 'N/A'}\n"
            f"   Type: {ep.mcp_type.value}"
        )

    prompt = f"""Rewrite these API endpoint descriptions for use as MCP (Model Context Protocol) tool/resource descriptions.

Rules:
- Be concise (max {MAX_DESCRIPTION_LENGTH} chars each)
- Start with an action verb for tools (Create, Get, Update, Delete, Search, etc.)
- Focus on WHAT it does, not HOW it works internally
- Remove implementation details, caveats, and links
- Use plain English, no jargon
- End with a period

Endpoints:
{chr(10).join(endpoint_data)}

Respond with ONLY a JSON array of objects with "index" and "description" keys. No markdown."""

    try:
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
        )

        import json
        content = response.choices[0].message.content.strip()
        # Strip markdown code fences if present
        if content.startswith("```"):
            content = content.split("\n", 1)[1].rsplit("```", 1)[0]
        results = json.loads(content)

        for item in results:
            idx = item.get("index", -1)
            desc = item.get("description", "")
            if 0 <= idx < len(endpoints) and desc:
                endpoints[idx].optimized_description = desc

    except Exception:
        # Fallback to heuristic mode for failed LLM calls
        for ep in endpoints:
            if not ep.optimized_description:
                raw = ep.summary or ep.description or ""
                ep.optimized_description = _clean_description(raw, ep)

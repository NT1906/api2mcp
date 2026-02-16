"""Intelligent endpoint analyzer — classifies endpoints into MCP component types."""

from __future__ import annotations

import re

from api2mcp.config import EndpointInfo, MCPComponentType, SpecAnalysis

# Paths that should be excluded by default (health, meta, etc.)
EXCLUDE_PATH_PATTERNS = [
    r"^/health$",
    r"^/healthz$",
    r"^/ready$",
    r"^/readyz$",
    r"^/live$",
    r"^/livez$",
    r"^/ping$",
    r"^/metrics$",
    r"^/status$",
    r"^/version$",
    r"^/info$",
    r"^/swagger",
    r"^/openapi",
    r"^/docs",
    r"^/redoc",
    r"/\.well-known/",
    r"^/favicon",
]

# Methods that indicate "action" (tool) vs "read" (resource)
TOOL_METHODS = {"post", "put", "patch", "delete"}
RESOURCE_METHODS = {"get", "head"}

# Path patterns indicating resources (stable data reads)
RESOURCE_PATH_INDICATORS = [
    r"/config(uration)?s?$",
    r"/settings?$",
    r"/schema(s)?$",
    r"/metadata$",
    r"/categories$",
    r"/tags$",
    r"/types$",
    r"/statuses$",
    r"/enums?$",
]


def analyze_endpoints(analysis: SpecAnalysis) -> SpecAnalysis:
    """Classify all endpoints in the analysis into MCP component types.

    Modifies endpoints in-place by setting their `mcp_type` field.

    Classification logic:
    1. Deprecated endpoints → EXCLUDE
    2. Health/meta paths → EXCLUDE
    3. POST/PUT/PATCH/DELETE → TOOL
    4. GET with path params → RESOURCE_TEMPLATE
    5. GET without path params → RESOURCE (if stable data) or TOOL (if action-like)
    """
    for endpoint in analysis.endpoints:
        endpoint.mcp_type = _classify_endpoint(endpoint)
    return analysis


def _classify_endpoint(endpoint: EndpointInfo) -> MCPComponentType:
    """Classify a single endpoint into an MCP component type."""
    # Rule 1: Deprecated endpoints are excluded
    if endpoint.deprecated:
        return MCPComponentType.EXCLUDE

    # Rule 2: Health/meta/docs paths are excluded
    if _matches_exclude_pattern(endpoint.path):
        return MCPComponentType.EXCLUDE

    # Rule 3: Non-GET methods are always tools (they perform actions)
    if endpoint.method in TOOL_METHODS:
        return MCPComponentType.TOOL

    # Rule 4+5: GET/HEAD — analyze further
    if endpoint.method in RESOURCE_METHODS:
        return _classify_read_endpoint(endpoint)

    # Fallback: OPTIONS, etc. → EXCLUDE
    return MCPComponentType.EXCLUDE


def _matches_exclude_pattern(path: str) -> bool:
    """Check if a path matches any exclusion pattern."""
    for pattern in EXCLUDE_PATH_PATTERNS:
        if re.search(pattern, path, re.IGNORECASE):
            return True
    return False


def _classify_read_endpoint(endpoint: EndpointInfo) -> MCPComponentType:
    """Classify a GET/HEAD endpoint as RESOURCE, RESOURCE_TEMPLATE, or TOOL."""
    has_path_params = bool(re.search(r"\{[^}]+\}", endpoint.path))

    # GET with path parameters → Resource Template
    if has_path_params:
        return MCPComponentType.RESOURCE_TEMPLATE

    # GET that looks like a stable data source → Resource
    if _is_stable_data_endpoint(endpoint):
        return MCPComponentType.RESOURCE

    # GET with query params (search/filter) → Tool (action-like)
    query_params = [p for p in endpoint.parameters if p.get("in") == "query"]
    if query_params:
        return MCPComponentType.TOOL

    # Simple GET without params → Resource
    return MCPComponentType.RESOURCE


def _is_stable_data_endpoint(endpoint: EndpointInfo) -> bool:
    """Heuristic: does this GET endpoint return stable/reference data?"""
    for pattern in RESOURCE_PATH_INDICATORS:
        if re.search(pattern, endpoint.path, re.IGNORECASE):
            return True
    return False


def get_classification_summary(analysis: SpecAnalysis) -> dict[str, list[str]]:
    """Get a summary of how endpoints were classified.

    Returns:
        Dict mapping MCPComponentType values to lists of endpoint display names.
    """
    summary: dict[str, list[str]] = {
        MCPComponentType.TOOL.value: [],
        MCPComponentType.RESOURCE.value: [],
        MCPComponentType.RESOURCE_TEMPLATE.value: [],
        MCPComponentType.EXCLUDE.value: [],
    }

    for endpoint in analysis.endpoints:
        display = f"{endpoint.method.upper():7s} {endpoint.path}"
        summary[endpoint.mcp_type.value].append(display)

    return summary

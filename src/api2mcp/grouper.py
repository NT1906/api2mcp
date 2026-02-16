"""Semantic endpoint grouper — reduces tool count by merging related CRUD endpoints."""

from __future__ import annotations

import re
from collections import defaultdict

from api2mcp.config import EndpointInfo, MCPComponentType, SpecAnalysis


def group_endpoints(analysis: SpecAnalysis) -> SpecAnalysis:
    """Group related endpoints to reduce the total number of MCP tools.

    Strategy:
    1. Group by OpenAPI tags (if available)
    2. Group by path prefix (CRUD operations on same resource)
    3. Assign group_name to each endpoint

    This doesn't merge endpoints — it just assigns group names that the
    generator can use for namespacing or sub-tool organization.
    """
    # Only group tools, not resources
    tools = [e for e in analysis.endpoints if e.mcp_type == MCPComponentType.TOOL]
    others = [e for e in analysis.endpoints if e.mcp_type != MCPComponentType.TOOL]

    # Strategy 1: Tag-based grouping
    tag_groups = _group_by_tags(tools)

    # Strategy 2: Path-based grouping for ungrouped endpoints
    ungrouped = [t for t in tools if not t.group_name]
    if ungrouped:
        _group_by_path_prefix(ungrouped)

    return analysis


def _group_by_tags(endpoints: list[EndpointInfo]) -> dict[str, list[EndpointInfo]]:
    """Group endpoints by their first OpenAPI tag."""
    groups: dict[str, list[EndpointInfo]] = defaultdict(list)

    for ep in endpoints:
        if ep.tags:
            tag = ep.tags[0]  # Use first tag as primary group
            group_name = _normalize_group_name(tag)
            ep.group_name = group_name
            groups[group_name].append(ep)

    return dict(groups)


def _group_by_path_prefix(endpoints: list[EndpointInfo]) -> dict[str, list[EndpointInfo]]:
    """Group endpoints by their path prefix (resource name)."""
    groups: dict[str, list[EndpointInfo]] = defaultdict(list)

    for ep in endpoints:
        prefix = _extract_resource_prefix(ep.path)
        if prefix:
            group_name = _normalize_group_name(prefix)
            ep.group_name = group_name
            groups[group_name].append(ep)

    return dict(groups)


def _extract_resource_prefix(path: str) -> str:
    """Extract the primary resource name from a path.

    Examples:
        /api/v1/users/{id}/posts → users
        /pets → pets
        /store/inventory → store
    """
    # Remove version prefixes
    clean = re.sub(r"^/(api/)?(v\d+/)?", "/", path)

    # Split and filter
    parts = clean.strip("/").split("/")
    # Filter out path params and get first meaningful segment
    resource_parts = [p for p in parts if not p.startswith("{")]

    if resource_parts:
        return resource_parts[0]
    return ""


def _normalize_group_name(name: str) -> str:
    """Normalize a string into a clean group name."""
    # Convert camelCase to snake_case
    name = re.sub(r"([a-z])([A-Z])", r"\1_\2", name)
    # Replace non-alphanum with underscore
    name = re.sub(r"[^a-zA-Z0-9]", "_", name)
    # Collapse multiple underscores and strip
    name = re.sub(r"_+", "_", name).strip("_").lower()
    return name


def get_group_summary(analysis: SpecAnalysis) -> dict[str, list[str]]:
    """Get a summary of endpoint groups.

    Returns:
        Dict mapping group names to lists of endpoint display names.
    """
    groups: dict[str, list[str]] = defaultdict(list)

    for ep in analysis.endpoints:
        group = ep.group_name or "(ungrouped)"
        display = f"{ep.method.upper():7s} {ep.path}"
        groups[group].append(display)

    return dict(groups)

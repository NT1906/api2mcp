"""OpenAPI specification parser and loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import yaml
from openapi_spec_validator import validate
from openapi_spec_validator.readers import read_from_filename

from api2mcp.config import AuthScheme, EndpointInfo, SpecAnalysis


def load_spec(source: str) -> dict[str, Any]:
    """Load an OpenAPI spec from a file path or URL.

    Args:
        source: File path (YAML/JSON) or URL to the OpenAPI spec.

    Returns:
        Parsed OpenAPI spec as a dictionary.

    Raises:
        FileNotFoundError: If the file doesn't exist.
        ValueError: If the spec format is invalid.
        httpx.HTTPError: If URL fetch fails.
    """
    if source.startswith(("http://", "https://")):
        return _load_from_url(source)
    return _load_from_file(source)


def _load_from_url(url: str) -> dict[str, Any]:
    """Fetch and parse an OpenAPI spec from a URL."""
    response = httpx.get(url, follow_redirects=True, timeout=30.0)
    response.raise_for_status()

    content_type = response.headers.get("content-type", "")
    text = response.text

    if "yaml" in content_type or "yml" in content_type or url.endswith((".yaml", ".yml")):
        return yaml.safe_load(text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return yaml.safe_load(text)


def _load_from_file(path: str) -> dict[str, Any]:
    """Load and parse an OpenAPI spec from a local file."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"OpenAPI spec not found: {path}")

    text = file_path.read_text(encoding="utf-8")
    if file_path.suffix in (".yaml", ".yml"):
        return yaml.safe_load(text)
    elif file_path.suffix == ".json":
        return json.loads(text)
    else:
        # Try JSON first, then YAML
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return yaml.safe_load(text)


def validate_spec(spec: dict[str, Any]) -> list[str]:
    """Validate an OpenAPI spec against the standard.

    Returns:
        List of validation error messages. Empty list means valid.
    """
    errors = []
    try:
        validate(spec)
    except Exception as e:
        errors.append(str(e))
    return errors


def parse_spec(spec: dict[str, Any]) -> SpecAnalysis:
    """Parse an OpenAPI spec into a structured SpecAnalysis.

    Args:
        spec: Parsed OpenAPI spec dictionary.

    Returns:
        SpecAnalysis with all endpoints, auth schemes, and metadata.
    """
    info = spec.get("info", {})
    title = info.get("title", "Untitled API")
    version = info.get("version", "0.0.0")
    description = info.get("description")

    # Extract base URL from servers
    base_url = _extract_base_url(spec)

    # Parse all endpoints
    endpoints = _parse_endpoints(spec)

    # Parse auth schemes
    auth_schemes = _parse_auth_schemes(spec)

    # Collect all tags
    tags = _collect_tags(spec)

    return SpecAnalysis(
        title=title,
        version=version,
        description=description,
        base_url=base_url,
        endpoints=endpoints,
        auth_schemes=auth_schemes,
        tags=tags,
    )


def _extract_base_url(spec: dict[str, Any]) -> str | None:
    """Extract the first server URL from the spec."""
    servers = spec.get("servers", [])
    if servers and isinstance(servers, list):
        url = servers[0].get("url", "")
        # Handle relative URLs
        if url and not url.startswith(("http://", "https://")):
            return None
        return url or None
    return None


def _parse_endpoints(spec: dict[str, Any]) -> list[EndpointInfo]:
    """Parse all endpoints from the paths section."""
    endpoints = []
    paths = spec.get("paths", {})
    http_methods = {"get", "post", "put", "patch", "delete", "head", "options"}

    for path, path_item in paths.items():
        if not isinstance(path_item, dict):
            continue

        # Path-level parameters apply to all operations
        path_params = path_item.get("parameters", [])

        for method in http_methods:
            operation = path_item.get(method)
            if not operation or not isinstance(operation, dict):
                continue

            # Merge path-level and operation-level parameters
            op_params = operation.get("parameters", [])
            merged_params = _merge_parameters(path_params, op_params)

            endpoint = EndpointInfo(
                path=path,
                method=method,
                operation_id=operation.get("operationId"),
                summary=operation.get("summary"),
                description=operation.get("description"),
                tags=operation.get("tags", []),
                parameters=merged_params,
                request_body=operation.get("requestBody"),
                responses=operation.get("responses", {}),
                security=operation.get("security", []),
                deprecated=operation.get("deprecated", False),
            )
            endpoints.append(endpoint)

    return endpoints


def _merge_parameters(
    path_params: list[dict], op_params: list[dict]
) -> list[dict]:
    """Merge path-level and operation-level parameters (operation wins)."""
    param_map: dict[str, dict] = {}

    for p in path_params:
        key = f"{p.get('in', '')}:{p.get('name', '')}"
        param_map[key] = p

    for p in op_params:
        key = f"{p.get('in', '')}:{p.get('name', '')}"
        param_map[key] = p  # Operation-level overrides

    return list(param_map.values())


def _parse_auth_schemes(spec: dict[str, Any]) -> list[AuthScheme]:
    """Parse security schemes from the components section."""
    schemes = []
    components = spec.get("components", {})
    security_schemes = components.get("securitySchemes", {})

    for name, scheme_data in security_schemes.items():
        if not isinstance(scheme_data, dict):
            continue

        scheme_type = scheme_data.get("type", "")
        auth = AuthScheme(
            type=scheme_type,
            scheme=scheme_data.get("scheme"),
            name=scheme_data.get("name"),
            location=scheme_data.get("in"),
            flows=scheme_data.get("flows"),
        )

        # Generate a sensible env var name
        auth.env_var = _generate_env_var(name, auth)
        schemes.append(auth)

    return schemes


def _generate_env_var(name: str, auth: AuthScheme) -> str:
    """Generate a suggested environment variable name for an auth scheme."""
    import re

    base = re.sub(r"[^a-zA-Z0-9]", "_", name).upper()

    if auth.type == "apiKey":
        return f"{base}_API_KEY"
    elif auth.type == "http" and auth.scheme == "bearer":
        return f"{base}_BEARER_TOKEN"
    elif auth.type == "http" and auth.scheme == "basic":
        return f"{base}_BASIC_AUTH"
    elif auth.type == "oauth2":
        return f"{base}_OAUTH_TOKEN"
    else:
        return f"{base}_AUTH"


def _collect_tags(spec: dict[str, Any]) -> list[str]:
    """Collect all unique tags from the spec (both top-level and per-operation)."""
    tags = set()

    # Top-level tags
    for tag in spec.get("tags", []):
        if isinstance(tag, dict) and "name" in tag:
            tags.add(tag["name"])

    # Tags from operations
    for path_item in spec.get("paths", {}).values():
        if not isinstance(path_item, dict):
            continue
        for method in ("get", "post", "put", "patch", "delete", "head", "options"):
            op = path_item.get(method)
            if isinstance(op, dict):
                for tag in op.get("tags", []):
                    tags.add(tag)

    return sorted(tags)

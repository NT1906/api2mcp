"""Auth scheme detection and scaffolding generator."""

from __future__ import annotations

from api2mcp.config import AuthScheme, SpecAnalysis


def detect_auth(analysis: SpecAnalysis) -> SpecAnalysis:
    """Detect and enrich auth schemes from the parsed spec.

    The parser already extracts raw auth schemes — this module
    enhances them with environment variable suggestions and
    generates scaffolding configuration.
    """
    for scheme in analysis.auth_schemes:
        if not scheme.env_var:
            scheme.env_var = _suggest_env_var(scheme, analysis.title)
    return analysis


def _suggest_env_var(scheme: AuthScheme, api_title: str) -> str:
    """Generate a sensible env var name based on API title and auth type."""
    import re

    prefix = re.sub(r"[^a-zA-Z0-9]", "_", api_title).upper()
    prefix = re.sub(r"_+", "_", prefix).strip("_")

    # Shorten common suffixes
    for suffix in ("_API", "_SERVICE", "_PLATFORM"):
        if prefix.endswith(suffix):
            prefix = prefix[: -len(suffix)]
            break

    if scheme.type == "apiKey":
        return f"{prefix}_API_KEY"
    elif scheme.type == "http" and scheme.scheme == "bearer":
        return f"{prefix}_TOKEN"
    elif scheme.type == "http" and scheme.scheme == "basic":
        return f"{prefix}_BASIC_AUTH"
    elif scheme.type == "oauth2":
        return f"{prefix}_OAUTH_TOKEN"
    return f"{prefix}_AUTH"


def generate_env_template(analysis: SpecAnalysis) -> str:
    """Generate a .env.example file content for auth configuration."""
    lines = [
        "# ===========================================",
        f"# Auth Configuration for {analysis.title}",
        "# ===========================================",
        "",
    ]

    if not analysis.auth_schemes:
        lines.append("# No authentication required by this API.")
        return "\n".join(lines)

    for scheme in analysis.auth_schemes:
        lines.append(f"# Auth type: {scheme.display_type}")
        lines.append(f"{scheme.env_var}=your-value-here")
        lines.append("")

    if analysis.base_url:
        lines.append("# API Base URL")
        lines.append(f"API_BASE_URL={analysis.base_url}")
        lines.append("")

    return "\n".join(lines)


def generate_auth_code(analysis: SpecAnalysis) -> str:
    """Generate Python auth configuration code for the MCP server."""
    if not analysis.auth_schemes:
        return ""

    lines = [
        "import os",
        "",
        "",
        "def get_auth_headers() -> dict[str, str]:",
        '    """Get authentication headers from environment variables."""',
        "    headers = {}",
    ]

    for scheme in analysis.auth_schemes:
        if scheme.type == "apiKey" and scheme.location == "header":
            lines.extend([
                f"",
                f"    # {scheme.display_type}",
                f'    {_var_name(scheme)} = os.environ.get("{scheme.env_var}", "")',
                f"    if {_var_name(scheme)}:",
                f'        headers["{scheme.name}"] = {_var_name(scheme)}',
            ])
        elif scheme.type == "http" and scheme.scheme == "bearer":
            lines.extend([
                f"",
                f"    # Bearer Token",
                f'    token = os.environ.get("{scheme.env_var}", "")',
                f"    if token:",
                f'        headers["Authorization"] = f"Bearer {{token}}"',
            ])
        elif scheme.type == "http" and scheme.scheme == "basic":
            lines.extend([
                f"",
                f"    # Basic Auth (format: username:password)",
                f'    basic_auth = os.environ.get("{scheme.env_var}", "")',
                f"    if basic_auth:",
                f"        import base64",
                f'        encoded = base64.b64encode(basic_auth.encode()).decode()',
                f'        headers["Authorization"] = f"Basic {{encoded}}"',
            ])
        elif scheme.type == "oauth2":
            lines.extend([
                f"",
                f"    # OAuth 2.0 Token",
                f'    oauth_token = os.environ.get("{scheme.env_var}", "")',
                f"    if oauth_token:",
                f'        headers["Authorization"] = f"Bearer {{oauth_token}}"',
            ])

    lines.extend([
        "",
        "    return headers",
        "",
    ])

    return "\n".join(lines)


def _var_name(scheme: AuthScheme) -> str:
    """Generate a Python variable name from an auth scheme."""
    return scheme.env_var.lower()

"""Configuration and data models for api2mcp."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class TransportType(str, Enum):
    """MCP server transport types."""

    STDIO = "stdio"
    HTTP = "http"
    SSE = "sse"


class MCPComponentType(str, Enum):
    """MCP component types for endpoint classification."""

    TOOL = "tool"
    RESOURCE = "resource"
    RESOURCE_TEMPLATE = "resource_template"
    EXCLUDE = "exclude"


@dataclass
class GeneratorConfig:
    """Configuration for the MCP server generator."""

    # Input
    spec_path: str = ""
    spec_url: str | None = None

    # Output
    output_dir: Path = field(default_factory=lambda: Path("./generated-mcp-server"))
    server_name: str = "generated-api-server"

    # Features
    transport: TransportType = TransportType.STDIO
    enable_grouping: bool = True
    optimize_with_llm: bool = False
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"

    # Auth
    auto_detect_auth: bool = True

    # Testing
    run_tests: bool = False
    test_live: bool = False
    base_url: str | None = None

    # Display
    interactive: bool = False
    verbose: bool = False


@dataclass
class EndpointInfo:
    """Parsed information about a single API endpoint."""

    path: str
    method: str
    operation_id: str | None = None
    summary: str | None = None
    description: str | None = None
    tags: list[str] = field(default_factory=list)
    parameters: list[dict] = field(default_factory=list)
    request_body: dict | None = None
    responses: dict = field(default_factory=dict)
    security: list[dict] = field(default_factory=list)
    deprecated: bool = False

    # Classification result (set by analyzer)
    mcp_type: MCPComponentType = MCPComponentType.TOOL
    optimized_description: str | None = None
    group_name: str | None = None

    @property
    def display_name(self) -> str:
        """Human-readable name for the endpoint."""
        if self.operation_id:
            return self.operation_id
        return f"{self.method.upper()} {self.path}"

    @property
    def tool_name(self) -> str:
        """Snake_case name suitable for MCP tool registration."""
        if self.operation_id:
            name = self.operation_id
        else:
            path_parts = self.path.strip("/").split("/")
            path_parts = [p.strip("{}") for p in path_parts]
            name = f"{self.method.lower()}_{'_'.join(path_parts)}"

        name = re.sub(r"[^a-zA-Z0-9]", "_", name)
        name = re.sub(r"_+", "_", name)
        name = name.strip("_").lower()
        return name

    @property
    def effective_description(self) -> str:
        """Best available description for the endpoint."""
        return self.optimized_description or self.summary or self.description or ""


@dataclass
class AuthScheme:
    """Detected authentication scheme from OpenAPI spec."""

    type: str  # apiKey, http, oauth2, openIdConnect
    scheme: str | None = None  # bearer, basic, etc.
    name: str | None = None  # header/query param name for apiKey
    location: str | None = None  # header, query, cookie
    flows: dict | None = None  # OAuth2 flows
    env_var: str = ""  # Suggested environment variable name

    @property
    def display_type(self) -> str:
        """Human-readable auth type string."""
        if self.type == "http" and self.scheme:
            return f"HTTP {self.scheme.title()}"
        if self.type == "apiKey":
            return f"API Key ({self.location}: {self.name})"
        if self.type == "oauth2":
            return "OAuth 2.0"
        return self.type


@dataclass
class SpecAnalysis:
    """Complete analysis result for an OpenAPI specification."""

    title: str
    version: str
    description: str | None
    base_url: str | None
    endpoints: list[EndpointInfo] = field(default_factory=list)
    auth_schemes: list[AuthScheme] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    @property
    def tools(self) -> list[EndpointInfo]:
        return [e for e in self.endpoints if e.mcp_type == MCPComponentType.TOOL]

    @property
    def resources(self) -> list[EndpointInfo]:
        return [e for e in self.endpoints if e.mcp_type == MCPComponentType.RESOURCE]

    @property
    def resource_templates(self) -> list[EndpointInfo]:
        return [e for e in self.endpoints if e.mcp_type == MCPComponentType.RESOURCE_TEMPLATE]

    @property
    def excluded(self) -> list[EndpointInfo]:
        return [e for e in self.endpoints if e.mcp_type == MCPComponentType.EXCLUDE]

    @property
    def stats(self) -> dict[str, int]:
        return {
            "total_endpoints": len(self.endpoints),
            "tools": len(self.tools),
            "resources": len(self.resources),
            "resource_templates": len(self.resource_templates),
            "excluded": len(self.excluded),
            "auth_schemes": len(self.auth_schemes),
            "tags": len(self.tags),
        }

from pathlib import Path

from api2mcp.analyzer import analyze_endpoints
from api2mcp.auth import detect_auth
from api2mcp.config import GeneratorConfig, MCPComponentType
from api2mcp.generator import generate_server
from api2mcp.parser import load_spec, parse_spec, validate_spec


FIXTURE = Path(__file__).parent / "fixtures" / "xquik-openapi.yaml"


def _analyze_xquik_fixture():
    spec = load_spec(str(FIXTURE))
    assert validate_spec(spec) == []

    analysis = parse_spec(spec)
    analyze_endpoints(analysis)
    detect_auth(analysis)
    return analysis


def test_xquik_fixture_parses_server_auth_and_parameters():
    analysis = _analyze_xquik_fixture()
    endpoints = {endpoint.operation_id: endpoint for endpoint in analysis.endpoints}

    assert analysis.title == "Xquik API"
    assert analysis.version == "1.0"
    assert analysis.base_url == "https://xquik.com"
    assert len(analysis.auth_schemes) == 1
    assert analysis.auth_schemes[0].display_type == "API Key (header: x-api-key)"
    assert analysis.auth_schemes[0].env_var == "XQUIK_API_KEY"

    search = endpoints["searchTweets"]
    assert search.path == "/api/v1/x/tweets/search"
    assert [param["name"] for param in search.parameters] == [
        "q",
        "queryType",
        "limit",
        "cursor",
    ]
    assert endpoints["getUserById"].parameters[0]["name"] == "id"


def test_xquik_fixture_classifies_search_and_profile_routes():
    analysis = _analyze_xquik_fixture()
    endpoints = {endpoint.operation_id: endpoint for endpoint in analysis.endpoints}

    assert endpoints["searchTweets"].mcp_type == MCPComponentType.TOOL
    assert endpoints["getUserById"].mcp_type == MCPComponentType.RESOURCE_TEMPLATE
    assert analysis.stats["tools"] == 1
    assert analysis.stats["resource_templates"] == 1


def test_xquik_fixture_generates_auth_and_base_url(tmp_path):
    analysis = _analyze_xquik_fixture()
    output = generate_server(
        analysis,
        GeneratorConfig(output_dir=tmp_path / "xquik-mcp", server_name="xquik"),
    )

    server = (output / "server.py").read_text(encoding="utf-8")
    env = (output / ".env.example").read_text(encoding="utf-8")
    readme = (output / "README.md").read_text(encoding="utf-8")

    assert 'BASE_URL = os.environ.get("API_BASE_URL", "https://xquik.com")' in server
    assert 'headers["x-api-key"] = xquik_api_key' in server
    assert 'params = {"q": q, "queryType": queryType, "limit": limit, "cursor": cursor}' in server
    assert "@mcp.resource(\"api://api/v1/x/users/{id}\"" in server
    assert "XQUIK_API_KEY=your-value-here" in env
    assert "Xquik API" in readme

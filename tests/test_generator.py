"""Tests for the MCP server generator module."""

import shutil
from pathlib import Path

import pytest

from api2mcp.config import GeneratorConfig, TransportType
from api2mcp.parser import load_spec, parse_spec
from api2mcp.analyzer import analyze_endpoints
from api2mcp.optimizer import optimize_descriptions
from api2mcp.auth import detect_auth
from api2mcp.generator import generate_server


FIXTURES_DIR = Path(__file__).parent / "fixtures"
OUTPUT_DIR = Path(__file__).parent / "_test_output"


@pytest.fixture(autouse=True)
def cleanup():
    """Clean up generated output after each test."""
    yield
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)


def _generate_petstore_server(**kwargs) -> Path:
    """Helper to generate a server from the petstore spec."""
    spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
    analysis = parse_spec(spec)
    analyze_endpoints(analysis)
    optimize_descriptions(analysis)
    detect_auth(analysis)

    config = GeneratorConfig(
        output_dir=OUTPUT_DIR,
        server_name="petstore",
        **kwargs,
    )
    return generate_server(analysis, config)


class TestGenerator:
    """Tests for server code generation."""

    def test_generates_server_file(self):
        output = _generate_petstore_server()
        assert (output / "server.py").exists()

    def test_generates_run_file(self):
        output = _generate_petstore_server()
        assert (output / "run.py").exists()

    def test_generates_requirements(self):
        output = _generate_petstore_server()
        req = (output / "requirements.txt").read_text()
        assert "fastmcp" in req
        assert "httpx" in req

    def test_generates_env_template(self):
        output = _generate_petstore_server()
        env = (output / ".env.example").read_text()
        assert "API_KEY" in env  # Should detect the apiKey auth

    def test_generates_readme(self):
        output = _generate_petstore_server()
        readme = (output / "README.md").read_text()
        assert "Petstore" in readme
        assert "api2mcp" in readme

    def test_server_file_is_valid_python(self):
        output = _generate_petstore_server()
        source = (output / "server.py").read_text()
        compile(source, "server.py", "exec")

    def test_run_file_is_valid_python(self):
        output = _generate_petstore_server()
        source = (output / "run.py").read_text()
        compile(source, "run.py", "exec")

    def test_server_contains_tools(self):
        output = _generate_petstore_server()
        source = (output / "server.py").read_text()
        assert "@mcp.tool" in source
        assert "def createpet" in source.lower().replace("_", "") or "def create_pet" in source

    def test_server_contains_resources(self):
        output = _generate_petstore_server()
        source = (output / "server.py").read_text()
        assert "@mcp.resource" in source

    def test_server_contains_auth(self):
        output = _generate_petstore_server()
        source = (output / "server.py").read_text()
        assert "get_auth_headers" in source

    def test_http_transport(self):
        output = _generate_petstore_server(transport=TransportType.HTTP)
        run_source = (output / "run.py").read_text()
        assert "streamable-http" in run_source

    def test_sse_transport(self):
        output = _generate_petstore_server(transport=TransportType.SSE)
        run_source = (output / "run.py").read_text()
        assert "sse" in run_source

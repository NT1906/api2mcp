"""Tests for the OpenAPI parser module."""

from pathlib import Path

import pytest

from api2mcp.parser import load_spec, parse_spec, validate_spec


FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestLoadSpec:
    """Tests for spec loading."""

    def test_load_yaml_file(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        assert isinstance(spec, dict)
        assert "openapi" in spec
        assert spec["info"]["title"] == "Petstore API"

    def test_load_nonexistent_file_raises(self):
        with pytest.raises(FileNotFoundError):
            load_spec("/nonexistent/path/spec.yaml")


class TestValidateSpec:
    """Tests for spec validation."""

    def test_valid_spec_returns_no_errors(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        errors = validate_spec(spec)
        assert errors == []

    def test_invalid_spec_returns_errors(self):
        errors = validate_spec({"not": "a valid spec"})
        assert len(errors) > 0


class TestParseSpec:
    """Tests for spec parsing."""

    def test_basic_info_extracted(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        assert analysis.title == "Petstore API"
        assert analysis.version == "1.0.0"
        assert analysis.description is not None
        assert analysis.base_url == "https://petstore.example.com/api/v1"

    def test_endpoints_extracted(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        assert len(analysis.endpoints) > 0
        # We should have endpoints for pets, store, users, health, metrics
        paths = {e.path for e in analysis.endpoints}
        assert "/pets" in paths
        assert "/pets/{petId}" in paths
        assert "/store/orders" in paths
        assert "/health" in paths

    def test_auth_schemes_detected(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        assert len(analysis.auth_schemes) == 2
        types = {s.type for s in analysis.auth_schemes}
        assert "apiKey" in types
        assert "http" in types

    def test_tags_collected(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        assert "pets" in analysis.tags
        assert "store" in analysis.tags
        assert "user" in analysis.tags

    def test_operation_ids_parsed(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        op_ids = {e.operation_id for e in analysis.endpoints if e.operation_id}
        assert "listPets" in op_ids
        assert "createPet" in op_ids
        assert "getPetById" in op_ids

    def test_deprecated_flag_parsed(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        metrics = [e for e in analysis.endpoints if e.path == "/metrics"]
        assert len(metrics) == 1
        assert metrics[0].deprecated is True

    def test_request_body_parsed(self):
        spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
        analysis = parse_spec(spec)

        create_pet = [e for e in analysis.endpoints if e.operation_id == "createPet"]
        assert len(create_pet) == 1
        assert create_pet[0].request_body is not None

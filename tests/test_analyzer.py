"""Tests for the endpoint analyzer module."""

from pathlib import Path

import pytest

from api2mcp.config import MCPComponentType
from api2mcp.parser import load_spec, parse_spec
from api2mcp.analyzer import analyze_endpoints, get_classification_summary


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _get_analyzed():
    """Helper to get an analyzed petstore spec."""
    spec = load_spec(str(FIXTURES_DIR / "petstore.yaml"))
    analysis = parse_spec(spec)
    return analyze_endpoints(analysis)


class TestAnalyzer:
    """Tests for endpoint classification."""

    def test_post_classified_as_tool(self):
        analysis = _get_analyzed()
        create_pet = [e for e in analysis.endpoints if e.operation_id == "createPet"]
        assert len(create_pet) == 1
        assert create_pet[0].mcp_type == MCPComponentType.TOOL

    def test_put_classified_as_tool(self):
        analysis = _get_analyzed()
        update_pet = [e for e in analysis.endpoints if e.operation_id == "updatePet"]
        assert len(update_pet) == 1
        assert update_pet[0].mcp_type == MCPComponentType.TOOL

    def test_delete_classified_as_tool(self):
        analysis = _get_analyzed()
        delete_pet = [e for e in analysis.endpoints if e.operation_id == "deletePet"]
        assert len(delete_pet) == 1
        assert delete_pet[0].mcp_type == MCPComponentType.TOOL

    def test_get_with_query_params_classified_as_tool(self):
        analysis = _get_analyzed()
        list_pets = [e for e in analysis.endpoints if e.operation_id == "listPets"]
        assert len(list_pets) == 1
        assert list_pets[0].mcp_type == MCPComponentType.TOOL

    def test_get_with_path_param_classified_as_resource_template(self):
        analysis = _get_analyzed()
        get_pet = [e for e in analysis.endpoints if e.operation_id == "getPetById"]
        assert len(get_pet) == 1
        assert get_pet[0].mcp_type == MCPComponentType.RESOURCE_TEMPLATE

    def test_simple_get_classified_as_resource(self):
        analysis = _get_analyzed()
        inventory = [e for e in analysis.endpoints if e.operation_id == "getInventory"]
        assert len(inventory) == 1
        assert inventory[0].mcp_type == MCPComponentType.RESOURCE

    def test_health_check_excluded(self):
        analysis = _get_analyzed()
        health = [e for e in analysis.endpoints if e.path == "/health"]
        assert len(health) == 1
        assert health[0].mcp_type == MCPComponentType.EXCLUDE

    def test_deprecated_excluded(self):
        analysis = _get_analyzed()
        metrics = [e for e in analysis.endpoints if e.path == "/metrics"]
        assert len(metrics) == 1
        assert metrics[0].mcp_type == MCPComponentType.EXCLUDE

    def test_stats_are_correct(self):
        analysis = _get_analyzed()
        stats = analysis.stats
        assert stats["total_endpoints"] > 0
        assert stats["tools"] > 0
        assert stats["excluded"] >= 2  # health + deprecated metrics

    def test_classification_summary(self):
        analysis = _get_analyzed()
        summary = get_classification_summary(analysis)
        assert "tool" in summary
        assert "resource" in summary
        assert "exclude" in summary
        assert len(summary["tool"]) > 0

"""Tests for the description optimizer module."""

import pytest

from api2mcp.config import EndpointInfo, MCPComponentType
from api2mcp.optimizer import _clean_description, _generate_fallback_description


class TestCleanDescription:
    """Tests for the heuristic description cleaner."""

    def test_strips_html_tags(self):
        ep = EndpointInfo(path="/test", method="post", mcp_type=MCPComponentType.TOOL)
        result = _clean_description("<b>Delete</b> a pet from the store", ep)
        assert "<b>" not in result
        assert "Delete" in result

    def test_strips_markdown_bold(self):
        ep = EndpointInfo(path="/test", method="get", mcp_type=MCPComponentType.RESOURCE)
        result = _clean_description("Returns **all** pets", ep)
        assert "**" not in result
        assert "all" in result

    def test_removes_implementation_details(self):
        ep = EndpointInfo(path="/test", method="post", mcp_type=MCPComponentType.TOOL)
        result = _clean_description(
            "This endpoint uses cursor-based pagination. Create a new pet.",
            ep,
        )
        assert "This endpoint" not in result

    def test_removes_see_also_references(self):
        ep = EndpointInfo(path="/test", method="delete", mcp_type=MCPComponentType.TOOL)
        result = _clean_description(
            "Removes a pet permanently. See also: PUT /pets/{id}",
            ep,
        )
        assert "See also" not in result

    def test_truncates_long_descriptions(self):
        ep = EndpointInfo(path="/test", method="get", mcp_type=MCPComponentType.RESOURCE)
        long_desc = "A " * 200
        result = _clean_description(long_desc, ep)
        assert len(result) <= 203  # 200 + ...

    def test_ends_with_period(self):
        ep = EndpointInfo(path="/test", method="get", mcp_type=MCPComponentType.RESOURCE)
        result = _clean_description("Returns a list of pets", ep)
        assert result.endswith(".")

    def test_empty_input_generates_fallback(self):
        ep = EndpointInfo(path="/pets", method="post", mcp_type=MCPComponentType.TOOL)
        result = _clean_description("", ep)
        assert len(result) > 0
        assert result.endswith(".")


class TestFallbackDescription:
    """Tests for fallback description generation."""

    def test_get_collection(self):
        ep = EndpointInfo(path="/pets", method="get")
        result = _generate_fallback_description(ep)
        assert "Retrieve" in result
        assert "pets" in result

    def test_post_resource(self):
        ep = EndpointInfo(path="/users", method="post")
        result = _generate_fallback_description(ep)
        assert "Create" in result
        assert "users" in result

    def test_delete_single(self):
        ep = EndpointInfo(path="/pets/{petId}", method="delete")
        result = _generate_fallback_description(ep)
        assert "Delete" in result
        assert "pet" in result  # Singularized

    def test_put_resource(self):
        ep = EndpointInfo(path="/users/{id}", method="put")
        result = _generate_fallback_description(ep)
        assert "Update" in result

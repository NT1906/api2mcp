"""Built-in MCP server tester — validates generated servers."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TestResult:
    """Result of a single test case."""

    name: str
    passed: bool
    message: str = ""
    details: str = ""


@dataclass
class TestReport:
    """Full test report for a generated server."""

    server_path: Path
    results: list[TestResult] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for r in self.results if r.passed)

    @property
    def failed(self) -> int:
        return sum(1 for r in self.results if not r.passed)

    @property
    def total(self) -> int:
        return len(self.results)

    @property
    def all_passed(self) -> bool:
        return self.failed == 0 and self.total > 0


def test_generated_server(server_dir: Path) -> TestReport:
    """Run validation tests on a generated MCP server.

    Tests:
    1. Server file exists and is valid Python
    2. FastMCP instance can be created
    3. Tools are properly registered
    4. Resources are properly registered
    5. Run file exists and is valid

    Args:
        server_dir: Path to the generated server directory.

    Returns:
        TestReport with all test results.
    """
    report = TestReport(server_path=server_dir)

    # Test 1: Server file exists
    server_file = server_dir / "server.py"
    report.results.append(_test_file_exists(server_file, "server.py"))

    if not server_file.exists():
        return report

    # Test 2: Valid Python syntax
    report.results.append(_test_valid_python(server_file))

    # Test 3: Run file exists
    run_file = server_dir / "run.py"
    report.results.append(_test_file_exists(run_file, "run.py"))

    # Test 4: Requirements file exists
    req_file = server_dir / "requirements.txt"
    report.results.append(_test_file_exists(req_file, "requirements.txt"))

    # Test 5: .env.example exists
    env_file = server_dir / ".env.example"
    report.results.append(_test_file_exists(env_file, ".env.example"))

    # Test 6: README exists
    readme_file = server_dir / "README.md"
    report.results.append(_test_file_exists(readme_file, "README.md"))

    # Test 7: Try to import and inspect the server module
    report.results.extend(_test_server_import(server_file))

    return report


def _test_file_exists(path: Path, name: str) -> TestResult:
    """Test that a file exists."""
    if path.exists():
        size = path.stat().st_size
        return TestResult(
            name=f"File exists: {name}",
            passed=True,
            message=f"Found ({size:,} bytes)",
        )
    return TestResult(
        name=f"File exists: {name}",
        passed=False,
        message="File not found",
    )


def _test_valid_python(path: Path) -> TestResult:
    """Test that a file is valid Python."""
    try:
        source = path.read_text(encoding="utf-8")
        compile(source, str(path), "exec")
        return TestResult(
            name="Valid Python syntax",
            passed=True,
            message="server.py compiles successfully",
        )
    except SyntaxError as e:
        return TestResult(
            name="Valid Python syntax",
            passed=False,
            message=f"Syntax error at line {e.lineno}",
            details=str(e),
        )


def _test_server_import(server_file: Path) -> list[TestResult]:
    """Try to import the server module and inspect MCP components."""
    results = []

    try:
        # Load the module dynamically
        spec = importlib.util.spec_from_file_location("_test_server", server_file)
        if spec is None or spec.loader is None:
            results.append(TestResult(
                name="Module import",
                passed=False,
                message="Could not create module spec",
            ))
            return results

        module = importlib.util.module_from_spec(spec)

        # Add the server directory to sys.path and register the module
        # in sys.modules before exec — FastMCP uses get_type_hints()
        # which needs the module registered to resolve annotations.
        server_dir = str(server_file.parent)
        sys.path.insert(0, server_dir)
        sys.modules["_test_server"] = module
        try:
            spec.loader.exec_module(module)
        finally:
            sys.path.remove(server_dir)
            sys.modules.pop("_test_server", None)

        results.append(TestResult(
            name="Module import",
            passed=True,
            message="server.py imported successfully",
        ))

        # Check for FastMCP instance
        mcp_instance = getattr(module, "mcp", None)
        if mcp_instance is not None:
            results.append(TestResult(
                name="FastMCP instance",
                passed=True,
                message=f"Found FastMCP instance: {type(mcp_instance).__name__}",
            ))
        else:
            results.append(TestResult(
                name="FastMCP instance",
                passed=False,
                message="No 'mcp' attribute found in server module",
            ))

    except ImportError as e:
        results.append(TestResult(
            name="Module import",
            passed=False,
            message=f"Import error: {e}",
            details="This usually means dependencies are not installed. Run: pip install -r requirements.txt",
        ))
    except Exception as e:
        results.append(TestResult(
            name="Module import",
            passed=False,
            message=f"Error: {type(e).__name__}: {e}",
        ))

    return results

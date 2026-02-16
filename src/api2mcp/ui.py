"""Rich TUI components for beautiful CLI output."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree
from rich.syntax import Syntax
from rich.text import Text
from rich import box

from api2mcp.config import MCPComponentType, SpecAnalysis
from api2mcp.tester import TestReport

console = Console()


def print_banner() -> None:
    """Print the api2mcp banner."""
    banner = Text()
    banner.append("  api", style="bold bright_cyan")
    banner.append("2", style="bold bright_yellow")
    banner.append("mcp", style="bold bright_magenta")
    banner.append("  ", style="")

    console.print()
    console.print(
        Panel(
            banner,
            subtitle="[dim]Intelligent OpenAPI → MCP Server Generator[/dim]",
            border_style="bright_cyan",
            padding=(0, 2),
        )
    )
    console.print()


def print_spec_summary(analysis: SpecAnalysis) -> None:
    """Print a summary of the parsed OpenAPI spec."""
    table = Table(
        title="📋 Spec Summary",
        box=box.ROUNDED,
        border_style="bright_cyan",
        title_style="bold bright_cyan",
    )

    table.add_column("Property", style="dim", width=20)
    table.add_column("Value", style="bright_white")

    table.add_row("Title", analysis.title)
    table.add_row("Version", analysis.version)
    table.add_row("Description", (analysis.description or "N/A")[:80])
    table.add_row("Base URL", analysis.base_url or "Not specified")
    table.add_row("Total Endpoints", str(len(analysis.endpoints)))
    table.add_row("Tags", ", ".join(analysis.tags) if analysis.tags else "None")

    if analysis.auth_schemes:
        auth_str = ", ".join(s.display_type for s in analysis.auth_schemes)
        table.add_row("Auth", auth_str)
    else:
        table.add_row("Auth", "[dim]None[/dim]")

    console.print(table)
    console.print()


def print_classification_table(analysis: SpecAnalysis) -> None:
    """Print a table showing how endpoints were classified."""
    table = Table(
        title="🔍 Endpoint Classification",
        box=box.ROUNDED,
        border_style="bright_yellow",
        title_style="bold bright_yellow",
    )

    table.add_column("Method", style="bold", width=8)
    table.add_column("Path", style="bright_white", min_width=30)
    table.add_column("MCP Type", width=18)
    table.add_column("Description", style="dim", max_width=40)

    type_styles = {
        MCPComponentType.TOOL: "[bold bright_green]🔧 Tool[/]",
        MCPComponentType.RESOURCE: "[bold bright_blue]📦 Resource[/]",
        MCPComponentType.RESOURCE_TEMPLATE: "[bold bright_magenta]📋 Template[/]",
        MCPComponentType.EXCLUDE: "[dim]⊘ Excluded[/]",
    }

    method_styles = {
        "get": "[bright_green]GET[/]",
        "post": "[bright_yellow]POST[/]",
        "put": "[bright_blue]PUT[/]",
        "patch": "[bright_cyan]PATCH[/]",
        "delete": "[bright_red]DELETE[/]",
        "head": "[dim]HEAD[/]",
        "options": "[dim]OPTIONS[/]",
    }

    for ep in analysis.endpoints:
        method_display = method_styles.get(ep.method, ep.method.upper())
        type_display = type_styles.get(ep.mcp_type, ep.mcp_type.value)
        desc = (ep.effective_description or "")[:40]

        table.add_row(method_display, ep.path, type_display, desc)

    console.print(table)
    console.print()

    # Stats summary
    stats = analysis.stats
    console.print(
        f"  [bright_green]✓ {stats['tools']} tools[/]  "
        f"[bright_blue]✓ {stats['resources']} resources[/]  "
        f"[bright_magenta]✓ {stats['resource_templates']} templates[/]  "
        f"[dim]⊘ {stats['excluded']} excluded[/]"
    )
    console.print()


def print_generation_result(output_dir: Path, analysis: SpecAnalysis) -> None:
    """Print the generated file tree."""
    tree = Tree(
        f"📁 [bold bright_cyan]{output_dir.name}/[/]",
        guide_style="dim",
    )

    files = sorted(output_dir.iterdir())
    for f in files:
        if f.is_file():
            size = f.stat().st_size
            icon = _get_file_icon(f.name)
            tree.add(f"{icon} [bright_white]{f.name}[/] [dim]({size:,} bytes)[/dim]")

    console.print(Panel(tree, title="📦 Generated Files", border_style="bright_green"))
    console.print()


def _get_file_icon(filename: str) -> str:
    """Get an icon for a file type."""
    icons = {
        ".py": "🐍",
        ".txt": "📄",
        ".md": "📝",
        ".env.example": "🔐",
        ".env": "🔐",
    }
    for ext, icon in icons.items():
        if filename.endswith(ext):
            return icon
    return "📄"


def print_test_report(report: TestReport) -> None:
    """Print test results in a beautiful table."""
    table = Table(
        title="🧪 Test Results",
        box=box.ROUNDED,
        border_style="bright_cyan" if report.all_passed else "bright_red",
        title_style="bold",
    )

    table.add_column("Test", style="bright_white", min_width=30)
    table.add_column("Status", width=8, justify="center")
    table.add_column("Message", style="dim")

    for result in report.results:
        status = "[bright_green]✓ PASS[/]" if result.passed else "[bright_red]✗ FAIL[/]"
        table.add_row(result.name, status, result.message)

    console.print(table)
    console.print()

    if report.all_passed:
        console.print(
            f"  [bold bright_green]✓ All {report.total} tests passed![/]"
        )
    else:
        console.print(
            f"  [bright_green]{report.passed} passed[/]  "
            f"[bright_red]{report.failed} failed[/]  "
            f"[dim]{report.total} total[/]"
        )
    console.print()


def print_success(message: str) -> None:
    """Print a success message."""
    console.print(f"  [bold bright_green]✓[/] {message}")


def print_error(message: str) -> None:
    """Print an error message."""
    console.print(f"  [bold bright_red]✗[/] {message}")


def print_warning(message: str) -> None:
    """Print a warning message."""
    console.print(f"  [bold bright_yellow]⚠[/] {message}")


def print_info(message: str) -> None:
    """Print an info message."""
    console.print(f"  [bold bright_cyan]ℹ[/] {message}")


def print_step(step: int, total: int, message: str) -> None:
    """Print a numbered step."""
    console.print(
        f"  [dim][{step}/{total}][/dim] [bright_white]{message}[/]"
    )

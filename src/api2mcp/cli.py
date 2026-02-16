"""CLI entry point for api2mcp."""

from __future__ import annotations

from pathlib import Path

import click

from api2mcp import __version__


@click.group()
@click.version_option(version=__version__, prog_name="api2mcp")
def main() -> None:
    """🔮 api2mcp — Intelligent OpenAPI → MCP Server Generator.

    Turn any REST API into an agent-optimized MCP server in seconds.
    """
    pass


@main.command()
@click.argument("spec", type=click.Path(exists=False))
@click.option(
    "--output", "-o",
    type=click.Path(),
    default=None,
    help="Output directory for the generated server.",
)
@click.option(
    "--name", "-n",
    type=str,
    default=None,
    help="Name for the generated MCP server.",
)
@click.option(
    "--transport", "-t",
    type=click.Choice(["stdio", "http", "sse"]),
    default="stdio",
    help="MCP transport type.",
)
@click.option(
    "--no-group",
    is_flag=True,
    default=False,
    help="Disable semantic endpoint grouping.",
)
@click.option(
    "--optimize-with-llm",
    is_flag=True,
    default=False,
    help="Use LLM to rewrite tool descriptions (requires OpenAI API key).",
)
@click.option(
    "--llm-api-key",
    type=str,
    default=None,
    envvar="OPENAI_API_KEY",
    help="OpenAI API key for LLM optimization.",
)
@click.option(
    "--llm-model",
    type=str,
    default="gpt-4o-mini",
    help="LLM model to use for description optimization.",
)
@click.option(
    "--base-url",
    type=str,
    default=None,
    help="Override the API base URL.",
)
@click.option(
    "--test",
    is_flag=True,
    default=False,
    help="Run validation tests after generation.",
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    default=False,
    help="Enable verbose output.",
)
def generate(
    spec: str,
    output: str | None,
    name: str | None,
    transport: str,
    no_group: bool,
    optimize_with_llm: bool,
    llm_api_key: str | None,
    llm_model: str,
    base_url: str | None,
    test: bool,
    verbose: bool,
) -> None:
    """Generate an MCP server from an OpenAPI spec.

    SPEC can be a local file path (YAML/JSON) or a URL.

    Examples:

        api2mcp generate petstore.yaml

        api2mcp generate https://petstore3.swagger.io/api/v3/openapi.json

        api2mcp generate api.yaml --output ./my-server --transport http --test
    """
    from api2mcp.config import GeneratorConfig, TransportType
    from rich.panel import Panel
    from api2mcp.ui import (
        console,
        print_banner,
        print_classification_table,
        print_error,
        print_generation_result,
        print_spec_summary,
        print_step,
        print_success,
        print_test_report,
        print_warning,
    )

    print_banner()

    # Build config
    config = GeneratorConfig(
        spec_path=spec,
        output_dir=Path(output) if output else Path(f"./{_slugify(name or 'mcp-server')}"),
        server_name=name or "generated-api-server",
        transport=TransportType(transport),
        enable_grouping=not no_group,
        optimize_with_llm=optimize_with_llm,
        llm_api_key=llm_api_key,
        llm_model=llm_model,
        base_url=base_url,
        run_tests=test,
        verbose=verbose,
    )

    total_steps = 5 + (1 if not no_group else 0) + (1 if test else 0)
    step = 0

    # Step 1: Load spec
    step += 1
    print_step(step, total_steps, "Loading OpenAPI spec...")
    try:
        from api2mcp.parser import load_spec, validate_spec, parse_spec

        raw_spec = load_spec(spec)
        print_success(f"Loaded spec from: {spec}")
    except FileNotFoundError:
        print_error(f"File not found: {spec}")
        raise SystemExit(1)
    except Exception as e:
        print_error(f"Failed to load spec: {e}")
        raise SystemExit(1)

    # Step 2: Validate
    step += 1
    print_step(step, total_steps, "Validating spec...")
    errors = validate_spec(raw_spec)
    if errors:
        print_warning(f"Validation warnings: {len(errors)}")
        if verbose:
            for err in errors:
                console.print(f"    [dim]{err[:100]}[/dim]")
    else:
        print_success("Spec is valid")

    # Step 3: Parse
    step += 1
    print_step(step, total_steps, "Parsing endpoints...")
    analysis = parse_spec(raw_spec)

    if name:
        config.server_name = name
    else:
        config.server_name = _slugify(analysis.title)
        if not output:
            config.output_dir = Path(f"./{config.server_name}-mcp")

    print_success(f"Found {len(analysis.endpoints)} endpoints")
    console.print()

    print_spec_summary(analysis)

    # Step 4: Analyze & classify
    step += 1
    print_step(step, total_steps, "Classifying endpoints...")
    from api2mcp.analyzer import analyze_endpoints

    analyze_endpoints(analysis)
    print_success("Endpoints classified")
    console.print()

    print_classification_table(analysis)

    # Step 4b: Group (optional)
    if config.enable_grouping:
        step += 1
        print_step(step, total_steps, "Grouping related endpoints...")
        from api2mcp.grouper import group_endpoints

        group_endpoints(analysis)
        groups = set(e.group_name for e in analysis.endpoints if e.group_name)
        print_success(f"Created {len(groups)} endpoint groups")

    # Step 5: Optimize descriptions
    step += 1
    print_step(step, total_steps, "Optimizing descriptions...")
    from api2mcp.optimizer import optimize_descriptions

    optimize_descriptions(
        analysis,
        use_llm=config.optimize_with_llm,
        api_key=config.llm_api_key,
        model=config.llm_model,
    )
    print_success("Descriptions optimized for agent consumption")

    # Step 6: Detect auth
    from api2mcp.auth import detect_auth
    detect_auth(analysis)
    if analysis.auth_schemes:
        print_success(
            f"Detected {len(analysis.auth_schemes)} auth scheme(s): "
            + ", ".join(s.display_type for s in analysis.auth_schemes)
        )

    # Step 7: Generate
    step += 1
    print_step(step, total_steps, "Generating MCP server...")
    from api2mcp.generator import generate_server

    output_path = generate_server(analysis, config)
    print_success(f"Server generated at: {output_path}")
    console.print()

    print_generation_result(output_path, analysis)

    # Step 8: Test (optional)
    if test:
        step += 1
        print_step(step, total_steps, "Running validation tests...")
        from api2mcp.tester import test_generated_server

        report = test_generated_server(output_path)
        print_test_report(report)

    # Final summary
    console.print(
        Panel(
            f"[bold bright_green]✓ MCP server generated successfully![/]\n\n"
            f"[bright_white]cd {output_path} && pip install -r requirements.txt && python run.py[/]",
            title="🚀 Next Steps",
            border_style="bright_green",
            padding=(1, 2),
        )
    )


@main.command()
@click.argument("spec", type=click.Path(exists=False))
@click.option("--verbose", "-v", is_flag=True, default=False, help="Show detailed info.")
def analyze(spec: str, verbose: bool) -> None:
    """Analyze an OpenAPI spec without generating anything.

    Preview how endpoints will be classified into MCP components.

    Examples:

        api2mcp analyze petstore.yaml

        api2mcp analyze https://petstore3.swagger.io/api/v3/openapi.json -v
    """
    from api2mcp.parser import load_spec, validate_spec, parse_spec
    from api2mcp.analyzer import analyze_endpoints
    from api2mcp.optimizer import optimize_descriptions
    from api2mcp.ui import (
        console,
        print_banner,
        print_classification_table,
        print_error,
        print_spec_summary,
        print_success,
    )

    print_banner()

    try:
        raw_spec = load_spec(spec)
        print_success(f"Loaded: {spec}")
    except Exception as e:
        print_error(f"Failed to load spec: {e}")
        raise SystemExit(1)

    errors = validate_spec(raw_spec)
    if errors:
        console.print(f"  [bright_yellow]⚠ {len(errors)} validation warning(s)[/]")

    analysis = parse_spec(raw_spec)
    analyze_endpoints(analysis)
    optimize_descriptions(analysis)

    console.print()
    print_spec_summary(analysis)
    print_classification_table(analysis)


@main.command()
@click.argument("server_dir", type=click.Path(exists=True))
def test(server_dir: str) -> None:
    """Test a generated MCP server.

    Validates the server structure, syntax, and component registration.

    Examples:

        api2mcp test ./my-mcp-server
    """
    from api2mcp.tester import test_generated_server
    from api2mcp.ui import print_banner, print_test_report, print_error

    print_banner()

    path = Path(server_dir)
    if not path.is_dir():
        print_error(f"Not a directory: {server_dir}")
        raise SystemExit(1)

    report = test_generated_server(path)
    print_test_report(report)

    if not report.all_passed:
        raise SystemExit(1)


def _slugify(text: str) -> str:
    """Convert text to a URL/filename-safe slug."""
    import re
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower())
    return slug.strip("-")


if __name__ == "__main__":
    main()

<div align="center">

# 🔮 api2mcp

### Turn any REST API into an AI-ready MCP server — in seconds.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![PyPI version](https://img.shields.io/badge/pypi-v0.1.0-orange.svg)](https://pypi.org/project/api2mcp/)

**api2mcp** intelligently converts OpenAPI specifications into optimized [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) servers powered by [FastMCP](https://github.com/jlowin/fastmcp). It doesn't just blindly wrap endpoints — it classifies, optimizes, groups, and scaffolds everything an AI agent needs.

</div>

---

## ✨ What Makes api2mcp Different?

| Feature | Description |
|---------|-------------|
| 🧠 **Smart Classification** | Automatically categorizes endpoints as Tools, Resources, Templates, or Excluded based on HTTP method, parameters, and semantics |
| ✍️ **Agent-Optimized Descriptions** | Rewrites verbose API descriptions into concise, action-oriented text that AI agents understand better |
| 📦 **Semantic Grouping** | Groups related endpoints by tags or path prefixes to reduce tool sprawl |
| 🔐 **Auth Detection** | Auto-detects API Key, Bearer, OAuth 2.0, and Basic auth schemes — generates `.env.example` and auth middleware |
| 🧪 **Built-in Testing** | Validates generated servers for file structure, syntax, importability, and FastMCP registration |
| 🎨 **Beautiful CLI** | Rich TUI output with color-coded tables, progress steps, file trees, and formatted panels |

---

## 🏗️ Architecture

<div align="center">

<img src="images/architecture.png" alt="api2mcp Architecture Pipeline" width="700"/>

</div>

The pipeline reads your OpenAPI spec and runs it through 7 intelligent stages:

```
OpenAPI Spec → Parse → Classify → Optimize → Group → Auth Detect → Generate → Test
```

---

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/nisarg/api2mcp.git
cd api2mcp

# Create virtual environment (Python 3.10+ required)
python3.10 -m venv .venv
source .venv/bin/activate

# Install in development mode
pip install -e ".[dev]"
```

### Generate Your First MCP Server

```bash
# From a local file
api2mcp generate petstore.yaml --test

# From a URL (works with any public OpenAPI spec!)
api2mcp generate https://petstore3.swagger.io/api/v3/openapi.json --test

# With custom output directory and name
api2mcp generate api.yaml --output ./my-server --name "My API" --test
```

---

## 📸 CLI in Action

### `api2mcp generate` — Full Server Generation

<img src="images/generate.png" alt="api2mcp generate command output" width="700"/>

Runs the complete pipeline: parse → classify → optimize → group → detect auth → generate server → run validation tests.

### `api2mcp analyze` — Preview Classification

<img src="images/analyze.png" alt="api2mcp analyze command output" width="700"/>

Preview how your API endpoints would be classified — without generating any files.

---

## 🔍 How Classification Works

api2mcp uses smart heuristics to decide how each endpoint should be exposed to AI agents:

| HTTP Method | Path Pattern | MCP Type | Reasoning |
|-------------|-------------|----------|-----------|
| `POST` | `/pets` | 🔧 **Tool** | Write operations are always tools |
| `PUT` | `/pets/{id}` | 🔧 **Tool** | Updates modify state |
| `DELETE` | `/pets/{id}` | 🔧 **Tool** | Deletions modify state |
| `GET` | `/pets?status=active` | 🔧 **Tool** | Query params = search/filter = action |
| `GET` | `/pets/{petId}` | 📋 **Template** | Path param = parameterized resource |
| `GET` | `/store/inventory` | 📦 **Resource** | Simple GET = static data |
| `GET` | `/health` | ⊘ **Excluded** | Health checks aren't useful for agents |
| Any | *(deprecated)* | ⊘ **Excluded** | Deprecated endpoints are skipped |

---

## � Generated Output Structure

```
my-api-mcp/
├── 🐍 server.py          # FastMCP server with all tools, resources & templates
├── 🐍 run.py              # Entry point to start the server
├── 📄 requirements.txt    # Dependencies (fastmcp, httpx, python-dotenv)
├── 🔐 .env.example        # Auto-generated auth configuration template
└── 📝 README.md           # Usage docs for the generated server
```

---

## ⚙️ CLI Reference

### `api2mcp generate [OPTIONS] SPEC`

| Option | Description | Default |
|--------|-------------|---------|
| `-o, --output PATH` | Output directory | Auto-generated from API title |
| `-n, --name TEXT` | Server name | From spec title |
| `-t, --transport` | Transport type: `stdio`, `http`, `sse` | `stdio` |
| `--no-group` | Disable semantic endpoint grouping | Grouping enabled |
| `--optimize-with-llm` | Use OpenAI to rewrite descriptions | Off |
| `--llm-api-key TEXT` | OpenAI API key (or set `OPENAI_API_KEY`) | — |
| `--base-url TEXT` | Override the API base URL | From spec |
| `--test` | Run validation tests after generation | Off |
| `-v, --verbose` | Enable verbose debug output | Off |

### `api2mcp analyze SPEC`
Preview endpoint classification without generating any files.

### `api2mcp test DIRECTORY`
Run validation tests on a previously generated server.

---

## 🧪 Running Tests

```bash
# Run the full test suite
pytest tests/ -v

# With coverage
pytest tests/ -v --cov=api2mcp
```

**Current status: 44/44 tests passing** ✅

---

## 🌐 Real-World Examples

### Swagger Petstore (from URL)

```bash
api2mcp generate https://petstore3.swagger.io/api/v3/openapi.json --test
```
→ 19 endpoints → 14 tools, 2 resources, 3 templates | OAuth 2.0 + API Key auth detected

### Your Own FastAPI App

```bash
# FastAPI serves OpenAPI spec at /openapi.json automatically!
api2mcp generate https://your-app.onrender.com/openapi.json --test
```

Check the [`examples/`](examples/) directory for pre-generated servers.

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| CLI Framework | [Click](https://click.palletsprojects.com/) |
| Terminal UI | [Rich](https://rich.readthedocs.io/) |
| MCP Framework | [FastMCP](https://github.com/jlowin/fastmcp) |
| HTTP Client | [httpx](https://www.python-httpx.org/) |
| OpenAPI Validation | [openapi-spec-validator](https://github.com/python-openapi/openapi-spec-validator) |
| Spec Parsing | [PyYAML](https://pyyaml.org/) |
| Optional LLM | [OpenAI](https://platform.openai.com/) |

---

## 📁 Project Structure

```
api2mcp/
├── src/api2mcp/
│   ├── cli.py          # Click CLI commands (generate, analyze, test)
│   ├── config.py       # Data models (EndpointInfo, AuthScheme, GeneratorConfig)
│   ├── parser.py       # OpenAPI spec loading, validation, parsing
│   ├── analyzer.py     # Endpoint classification engine
│   ├── optimizer.py    # Description optimization (heuristic + LLM)
│   ├── grouper.py      # Semantic endpoint grouping
│   ├── auth.py         # Auth detection and code scaffolding
│   ├── generator.py    # FastMCP server code generation
│   ├── tester.py       # Built-in validation test runner
│   └── ui.py           # Rich TUI components
├── tests/              # Test suite (44 tests)
├── examples/           # Pre-generated example servers
├── images/             # Screenshots for documentation
└── pyproject.toml      # Project configuration
```


<div align="center">

**Built with [Antigravity](https://antigravity.google/)**


</div>

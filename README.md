# Oracle Agent MCP Server (FastMCP)

A safe, GitHub-ready **Model Context Protocol (MCP)** server built with **FastMCP** and `oracledb` that connects AI agents such as **Devin**, **GitHub Copilot**, and **Cursor** to **Oracle Database (12c+)** using **Python 3.11+**.

## Complete Tool Suite (14 Tools)

| MCP Tool | Purpose | Permission / Safety |
| :--- | :--- | :--- |
| `list_tables` | Discover database tables (by schema or name filter) | Read |
| `describe_table` | Inspect columns, types, nullability, and constraints | Read |
| `execute_select` | Execute single validated `SELECT` / `WITH` queries | Read (`SET TRANSACTION READ ONLY`) |
| `get_plsql_source` | Inspect stored procedure, function, or package source | Read (`ALL_SOURCE` / `USER_SOURCE`) |
| `execute_function` | Execute Oracle functions (auto-fallback to source on `ORA-01031`) | Controlled |
| `execute_procedure` | Execute Oracle procedures (auto-fallback to source on `ORA-01031`) | Controlled |
| `generate_mock_data` | Generate realistic schema-aware synthetic records & SQL previews | No DB write required |
| `insert_test_data` | Insert mock records into approved test/mock schemas only | Test only (allowlist + flag) |
| `explain_sql` | Generate Oracle execution plan via `EXPLAIN PLAN FOR` + `DBMS_XPLAN` | Read-only SQL only |
| `analyze_query_performance` | Explain plan + heuristic performance warnings (full scans, etc.) | Read-only SQL only |
| `discover_dependencies` | Inspect upstream/downstream object dependencies (`ALL_DEPENDENCIES`) | Read |
| `execute_test_scenario` | Run a structured test scenario (`SELECT` checks + expected assertions) | Read / Test |
| `compare_expected_actual` | Diff expected vs. actual row sets (missing, extra, mismatched rows) | No DB access required |
| `generate_test_report` | Format scenario & comparison results into Markdown/JSON reports | No DB access required |

> **Hard Safety Guardrail:** `DELETE`, `DROP`, `TRUNCATE`, `ALTER`, `CREATE`, `RENAME`, `GRANT`, `REVOKE`, `FLASHBACK`, and `PURGE` are blocked across all tools.

## Documentation (`docs/`)

- [`docs/01-mcp-guide-layman.md`](docs/01-mcp-guide-layman.md) — Plain-English guide: What MCP is, how it works, how AI agents interact with it, and how to get the best results.
- [`docs/02-tools-reference.md`](docs/02-tools-reference.md) — Tool reference, permission model, and example agent workflows.

## Project Structure

```text
oracle-agent-mcp/
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── docs/
│   ├── 01-mcp-guide-layman.md
│   └── 02-tools-reference.md
├── src/
│   └── oracle_mcp/
│       ├── __init__.py
│       ├── config.py
│       ├── guardrails.py
│       ├── oracle_client.py
│       ├── schema_tools.py
│       ├── plsql_fallback.py
│       ├── mock_data.py
│       ├── testing_tools.py
│       └── server.py
└── tests/
    ├── test_guardrails.py
    ├── test_plsql_fallback.py
    └── test_comparison_and_report.py
```

## Quick Start (Oracle 12c + Python 3.11+)

```bash
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env
# Edit .env with your Oracle DSN, credentials, and MOCK_ALLOWED_SCHEMAS
pytest -v
```

### Run the Server

- **STDIO (GitHub Copilot / Cursor):**
  ```bash
  python3 -m oracle_mcp.server
  ```
- **Streamable HTTP (Devin / remote agents):**
  ```bash
  MCP_TRANSPORT=http MCP_HOST=0.0.0.0 MCP_PORT=8000 python3 -m oracle_mcp.server
  ```

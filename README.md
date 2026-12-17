# Oracle Agent MCP Server (FastMCP)

A production-ready **Model Context Protocol (MCP)** server built with **FastMCP** and `oracledb` that lets AI agents such as **Devin**, **GitHub Copilot**, and **Cursor** safely interact with Oracle Database.

## Key Capabilities

1. **Read-Only SQL Execution (`run_select_query`)**
   - Executes validated `SELECT` / `WITH` (CTE) queries inside a read-only transaction (`SET TRANSACTION READ ONLY`).
   - Enforces a configurable row limit (`MAX_ROWS`).
2. **Stored Procedures & Functions (`execute_plsql_unit`)**
   - Runs allowed Oracle procedures and functions after static safety inspection.
   - **Automatic Fallback on Privilege Errors (`ORA-01031` / `ORA-06550`)**: When a user lacks `EXECUTE` permission on a procedure or function, the server automatically queries `ALL_SOURCE` to inspect the PL/SQL body, extracts embedded `SELECT` queries, and returns them so the agent can execute safe read queries to formulate the equivalent result.
3. **Schema-Aware Mock Data Generation (`generate_mock_data`)**
   - Inspects `ALL_TAB_COLUMNS` and `ALL_CONSTRAINTS` (`NOT NULL`, lengths, precision/scale, data types).
   - Generates realistic synthetic rows (returned as JSON and SQL `INSERT` preview).
   - Optionally inserts mock rows **only** when `ALLOW_MOCK_DB_INSERT=true` and the target schema is listed in `MOCK_ALLOWED_SCHEMAS`.
4. **Hard Destructive-Operation Blocklist**
   - Blocks `DELETE`, `DROP`, `TRUNCATE`, `ALTER`, `CREATE`, `RENAME`, `GRANT`, `REVOKE`, `FLASHBACK`, and `PURGE` before execution (after stripping SQL comments and string literals).
   - Never allows multi-statement injection in read-only queries.

## Project Structure

```text
oracle-agent-mcp/
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
├── src/
│   └── oracle_mcp/
│       ├── __init__.py
│       ├── config.py          # Environment config & schema allowlists
│       ├── guardrails.py      # SQL/PL-SQL safety validator & destructive blocker
│       ├── oracle_client.py   # oracledb connection pool & read-only session helpers
│       ├── plsql_fallback.py  # ALL_SOURCE reader & SELECT extractor on ORA-01031
│       ├── mock_data.py       # Schema-aware synthetic data builder
│       └── server.py          # FastMCP server (stdio & Streamable HTTP)
└── tests/
    ├── test_guardrails.py
    └── test_plsql_fallback.py
```

## Quick Start

### 1. Install Dependencies

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your Oracle DSN, credentials, and allowed mock schemas
```

### 3. Run the Server

**Local / IDE (STDIO — default for GitHub Copilot / Cursor):**
```bash
python -m oracle_mcp.server
```

**Remote / Cloud Agents (Streamable HTTP — e.g., Devin):**
```bash
MCP_TRANSPORT=http MCP_HOST=0.0.0.0 MCP_PORT=8000 python -m oracle_mcp.server
```

Or using the FastMCP CLI:
```bash
fastmcp run src/oracle_mcp/server.py:mcp
```

### 4. GitHub Copilot / MCP Client Config Example

```json
{
  "servers": {
    "oracle-agent-mcp": {
      "command": "python",
      "args": ["-m", "oracle_mcp.server"],
      "env": {
        "ORACLE_USER": "your_readonly_user",
        "ORACLE_PASSWORD": "your_password",
        "ORACLE_DSN": "host:1521/service_name",
        "ALLOW_MOCK_DB_INSERT": "false",
        "MOCK_ALLOWED_SCHEMAS": "DEV_SANDBOX,MOCK_SCHEMA"
      }
    }
  }
}
```

## Running Tests

```bash
pytest -v
```

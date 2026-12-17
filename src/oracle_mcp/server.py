from typing import Any
from fastmcp import FastMCP

from .config import Settings
from .guardrails import SQLSafetyError, validate_identifier, validate_plsql_call
from .oracle_client import OracleClient
from .plsql_fallback import fetch_plsql_source_and_queries, is_privilege_error
from .mock_data import (
    build_insert_sql_preview,
    fetch_table_columns,
    generate_mock_rows,
    insert_mock_rows_if_allowed,
)
from .schema_tools import (
    analyze_query_performance as _analyze_query_performance,
    describe_table as _describe_table,
    discover_dependencies as _discover_dependencies,
    explain_sql as _explain_sql,
    list_tables as _list_tables,
)
from .testing_tools import (
    compare_expected_actual as _compare_expected_actual,
    generate_test_report as _generate_test_report,
)

settings = Settings.from_env()
oracle_client = OracleClient(settings)

mcp = FastMCP(
    name="oracle-agent-mcp",
    instructions=(
        "Safe Oracle Database 12c+ MCP server built with FastMCP. "
        "Provides 14 tools covering discovery, read-only SQL, guarded PL/SQL execution "
        "with automatic ALL_SOURCE fallback on ORA-01031, mock data generation, "
        "execution plan analysis, dependency discovery, and automated test reporting. "
        "DELETE, DROP, TRUNCATE, and destructive DDL are strictly blocked."
    ),
)


@mcp.tool
def list_tables(owner: str | None = None, name_like: str | None = None, max_rows: int = 100) -> dict[str, Any]:
    """Discover database tables (filtered optionally by schema owner or LIKE pattern)."""
    try:
        return _list_tables(oracle_client, owner=owner, name_like=name_like, max_rows=max_rows)
    except Exception as exc:
        return {"error": "list_tables_error", "detail": str(exc)}


@mcp.tool
def describe_table(owner: str, table_name: str) -> dict[str, Any]:
    """Understand columns, data types, nullability, defaults, and constraints for a table."""
    try:
        return _describe_table(oracle_client, owner=owner, table_name=table_name)
    except Exception as exc:
        return {"error": "describe_table_error", "detail": str(exc)}


@mcp.tool
def execute_select(sql: str, max_rows: int = 100) -> dict[str, Any]:
    """Execute a single read-only SELECT or WITH (CTE) query inside SET TRANSACTION READ ONLY."""
    try:
        return oracle_client.execute_select(sql=sql, max_rows=max_rows)
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"error": "execution_error", "detail": str(exc)}


@mcp.tool
def get_plsql_source(object_name: str, owner: str | None = None) -> dict[str, Any]:
    """Inspect stored procedure, function, or package body source and extract SELECT queries."""
    try:
        return fetch_plsql_source_and_queries(oracle_client, object_name=object_name, owner=owner)
    except Exception as exc:
        return {"error": "inspection_error", "detail": str(exc)}


def _run_plsql(object_name: str, owner: str | None, unit_type: str, args: list[Any] | None) -> dict[str, Any]:
    try:
        safe_name = validate_identifier(object_name, "object_name")
        safe_owner = validate_identifier(owner, "owner") if owner else None
        full_name = f"{safe_owner}.{safe_name}" if safe_owner else safe_name
        call_args = args or []
        placeholders = ", ".join(f":arg{i}" for i in range(len(call_args)))
        binds = {f"arg{i}": val for i, val in enumerate(call_args)}

        if unit_type == "FUNCTION":
            plsql_stmt = f"SELECT {full_name}({placeholders}) AS result FROM dual"
            validate_plsql_call(plsql_stmt)
            with oracle_client.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(plsql_stmt, binds)
                    row = cursor.fetchone()
                    return {"status": "executed", "result": row[0] if row else None}
        else:
            plsql_stmt = f"BEGIN {full_name}({placeholders}); END;"
            validate_plsql_call(plsql_stmt)
            with oracle_client.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(plsql_stmt, binds)
                    return {"status": "executed", "message": f"Procedure {full_name} executed."}
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        if is_privilege_error(exc):
            fallback = fetch_plsql_source_and_queries(oracle_client, object_name=object_name, owner=owner)
            return {
                "status": "fallback_source_inspection",
                "reason": str(exc),
                "guidance": (
                    "EXECUTE privilege was denied. Inspect extracted_select_queries or source "
                    "and run safe SELECT queries via execute_select to formulate the result."
                ),
                **fallback,
            }
        return {"error": "execution_error", "detail": str(exc)}


@mcp.tool
def execute_function(object_name: str, owner: str | None = None, args: list[Any] | None = None) -> dict[str, Any]:
    """Execute an approved Oracle function (auto-fallback to ALL_SOURCE on ORA-01031)."""
    return _run_plsql(object_name, owner, "FUNCTION", args)


@mcp.tool
def execute_procedure(object_name: str, owner: str | None = None, args: list[Any] | None = None) -> dict[str, Any]:
    """Execute an approved Oracle stored procedure (auto-fallback to ALL_SOURCE on ORA-01031)."""
    return _run_plsql(object_name, owner, "PROCEDURE", args)


@mcp.tool
def generate_mock_data(
    owner: str,
    table_name: str,
    row_count: int = 5,
    column_overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate realistic schema-aware synthetic records and SQL INSERT previews (no DB write)."""
    try:
        columns = fetch_table_columns(oracle_client, owner, table_name)
        if not columns:
            return {"error": "table_not_found", "detail": f"No columns found for {owner}.{table_name}."}
        rows = generate_mock_rows(columns, row_count=row_count, overrides=column_overrides)
        preview = build_insert_sql_preview(owner, table_name, rows)
        return {
            "owner": owner.upper(),
            "table_name": table_name.upper(),
            "row_count": len(rows),
            "mock_rows": rows,
            "sql_preview": preview,
        }
    except Exception as exc:
        return {"error": "mock_generation_error", "detail": str(exc)}


@mcp.tool
def insert_test_data(owner: str, table_name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Insert mock records into approved test tables only (requires ALLOW_MOCK_DB_INSERT=true and MOCK_ALLOWED_SCHEMAS)."""
    try:
        return insert_mock_rows_if_allowed(oracle_client, owner, table_name, rows)
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"error": "insert_error", "detail": str(exc)}


@mcp.tool
def explain_sql(sql: str) -> dict[str, Any]:
    """Explain the Oracle execution plan for a read-only SELECT or WITH query."""
    try:
        return _explain_sql(oracle_client, sql)
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"error": "explain_error", "detail": str(exc)}


@mcp.tool
def analyze_query_performance(sql: str) -> dict[str, Any]:
    """Analyze execution plan and return heuristic performance findings for a read-only query."""
    try:
        return _analyze_query_performance(oracle_client, sql)
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"error": "performance_analysis_error", "detail": str(exc)}


@mcp.tool
def discover_dependencies(object_name: str, owner: str | None = None) -> dict[str, Any]:
    """Discover upstream and downstream database object dependencies via ALL_DEPENDENCIES."""
    try:
        return _discover_dependencies(oracle_client, object_name=object_name, owner=owner)
    except Exception as exc:
        return {"error": "dependency_error", "detail": str(exc)}


@mcp.tool
def execute_test_scenario(
    scenario_name: str,
    sql: str,
    expected_rows: list[dict[str, Any]],
    key_columns: list[str] | None = None,
    max_rows: int = 200,
) -> dict[str, Any]:
    """Run a read-only SQL test scenario and compare actual rows against expected rows."""
    try:
        query_res = oracle_client.execute_select(sql=sql, max_rows=max_rows)
        diff = _compare_expected_actual(expected_rows, query_res["rows"], key_columns=key_columns)
        return {"scenario_name": scenario_name, **diff}
    except SQLSafetyError as exc:
        return {"scenario_name": scenario_name, "passed": False, "error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"scenario_name": scenario_name, "passed": False, "error": "execution_error", "detail": str(exc)}


@mcp.tool
def compare_expected_actual(
    expected_rows: list[dict[str, Any]],
    actual_rows: list[dict[str, Any]],
    key_columns: list[str] | None = None,
) -> dict[str, Any]:
    """Compare expected vs actual row sets (no DB access required)."""
    return _compare_expected_actual(expected_rows, actual_rows, key_columns=key_columns)


@mcp.tool
def generate_test_report(
    title: str,
    scenario_results: list[dict[str, Any]],
    output_format: str = "markdown",
) -> dict[str, Any]:
    """Generate a Markdown or JSON test report from scenario/comparison results."""
    return _generate_test_report(title, scenario_results, output_format=output_format)


def main() -> None:
    if settings.mcp_transport == "http":
        mcp.run(transport="http", host=settings.mcp_host, port=settings.mcp_port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()

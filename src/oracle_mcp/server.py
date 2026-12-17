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

settings = Settings.from_env()
oracle_client = OracleClient(settings)

mcp = FastMCP(
    name="oracle-agent-mcp",
    instructions=(
        "Safe Oracle Database MCP server for AI agents. "
        "Supports read-only SELECT queries, guarded PL/SQL procedure/function calls "
        "with automatic ALL_SOURCE fallback on ORA-01031 privilege errors, and "
        "schema-aware mock data generation. DELETE, DROP, TRUNCATE, and destructive DDL are strictly blocked."
    ),
)


@mcp.tool
def run_select_query(
    sql: str,
    max_rows: int = 100,
) -> dict[str, Any]:
    """Execute a single read-only SELECT or WITH (CTE) query against Oracle Database.

    Blocks DELETE, DROP, TRUNCATE, ALTER, CREATE, UPDATE, INSERT, MERGE, GRANT, and REVOKE.
    """
    try:
        return oracle_client.execute_select(sql=sql, max_rows=max_rows)
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"error": "execution_error", "detail": str(exc)}


@mcp.tool
def execute_plsql_unit(
    object_name: str,
    owner: str | None = None,
    unit_type: str = "FUNCTION",
    args: list[Any] | None = None,
) -> dict[str, Any]:
    """Execute an Oracle function or procedure safely.

    If the DB user lacks EXECUTE privileges (ORA-01031 / ORA-06550), automatically falls back
    to reading ALL_SOURCE / USER_SOURCE and returns embedded SELECT queries so the agent
    can run them via run_select_query to formulate the equivalent result.
    """
    try:
        safe_name = validate_identifier(object_name, "object_name")
        safe_owner = validate_identifier(owner, "owner") if owner else None
        full_name = f"{safe_owner}.{safe_name}" if safe_owner else safe_name
        utype = unit_type.strip().upper()
        call_args = args or []
        placeholders = ", ".join(f":arg{i}" for i in range(len(call_args)))
        binds = {f"arg{i}": val for i, val in enumerate(call_args)}

        if utype == "FUNCTION":
            plsql_stmt = f"SELECT {full_name}({placeholders}) AS result FROM dual"
            validate_plsql_call(plsql_stmt)
            with oracle_client.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(plsql_stmt, binds)
                    row = cursor.fetchone()
                    return {"status": "executed", "result": row[0] if row else None}
        elif utype == "PROCEDURE":
            plsql_stmt = f"BEGIN {full_name}({placeholders}); END;"
            validate_plsql_call(plsql_stmt)
            with oracle_client.connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute(plsql_stmt, binds)
                    return {"status": "executed", "message": f"Procedure {full_name} executed."}
        else:
            return {"error": "invalid_unit_type", "detail": "unit_type must be FUNCTION or PROCEDURE."}

    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        if is_privilege_error(exc):
            fallback = fetch_plsql_source_and_queries(
                client=oracle_client,
                object_name=object_name,
                owner=owner,
            )
            return {
                "status": "fallback_source_inspection",
                "reason": str(exc),
                "guidance": (
                    "EXECUTE privilege was denied. Inspect extracted_select_queries or source "
                    "below and run safe SELECT queries via run_select_query to formulate the result."
                ),
                **fallback,
            }
        return {"error": "execution_error", "detail": str(exc)}


@mcp.tool
def inspect_plsql_source(
    object_name: str,
    owner: str | None = None,
) -> dict[str, Any]:
    """Directly inspect a function, procedure, or package body from ALL_SOURCE / USER_SOURCE
    and extract SELECT queries for read-only analysis."""
    try:
        return fetch_plsql_source_and_queries(
            client=oracle_client,
            object_name=object_name,
            owner=owner,
        )
    except Exception as exc:
        return {"error": "inspection_error", "detail": str(exc)}


@mcp.tool
def generate_mock_data(
    owner: str,
    table_name: str,
    row_count: int = 5,
    column_overrides: dict[str, Any] | None = None,
    insert_into_db: bool = False,
) -> dict[str, Any]:
    """Generate schema-aware mock rows and SQL INSERT previews for an Oracle table.

    Database insertion only executes when insert_into_db=True AND ALLOW_MOCK_DB_INSERT=true
    AND the target schema is listed in MOCK_ALLOWED_SCHEMAS.
    """
    try:
        columns = fetch_table_columns(oracle_client, owner, table_name)
        if not columns:
            return {"error": "table_not_found", "detail": f"No columns found for {owner}.{table_name}."}

        rows = generate_mock_rows(columns, row_count=row_count, overrides=column_overrides)
        preview = build_insert_sql_preview(owner, table_name, rows)
        response: dict[str, Any] = {
            "owner": owner.upper(),
            "table_name": table_name.upper(),
            "row_count": len(rows),
            "mock_rows": rows,
            "sql_preview": preview,
            "db_inserted": False,
        }

        if insert_into_db:
            insert_result = insert_mock_rows_if_allowed(oracle_client, owner, table_name, rows)
            response["db_inserted"] = True
            response["insert_result"] = insert_result

        return response
    except SQLSafetyError as exc:
        return {"error": "safety_violation", "detail": str(exc)}
    except Exception as exc:
        return {"error": "mock_generation_error", "detail": str(exc)}


def main() -> None:
    if settings.mcp_transport == "http":
        mcp.run(transport="http", host=settings.mcp_host, port=settings.mcp_port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()

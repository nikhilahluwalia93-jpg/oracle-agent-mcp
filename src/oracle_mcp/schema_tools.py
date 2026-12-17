import uuid
from typing import Any

from .guardrails import validate_identifier, validate_read_only_sql
from .oracle_client import OracleClient


def list_tables(
    client: OracleClient,
    owner: str | None = None,
    name_like: str | None = None,
    max_rows: int = 100,
) -> dict[str, Any]:
    binds: dict[str, Any] = {}
    if owner:
        safe_owner = validate_identifier(owner, "owner")
        sql = "SELECT owner, table_name, num_rows, last_analyzed FROM all_tables WHERE owner = :owner"
        binds["owner"] = safe_owner
    else:
        sql = "SELECT USER AS owner, table_name, num_rows, last_analyzed FROM user_tables WHERE 1=1"

    if name_like:
        sql += " AND UPPER(table_name) LIKE UPPER(:name_like)"
        binds["name_like"] = name_like

    sql += " ORDER BY table_name"
    return client.execute_select(sql, binds=binds, max_rows=max_rows)


def describe_table(
    client: OracleClient,
    owner: str,
    table_name: str,
) -> dict[str, Any]:
    safe_owner = validate_identifier(owner, "owner")
    safe_table = validate_identifier(table_name, "table_name")

    col_sql = (
        "SELECT column_id, column_name, data_type, data_length, data_precision, data_scale, nullable, data_default "
        "FROM all_tab_columns "
        "WHERE owner = :owner AND table_name = :table_name "
        "ORDER BY column_id"
    )
    cons_sql = (
        "SELECT c.constraint_name, c.constraint_type, c.status, cc.column_name, cc.position "
        "FROM all_constraints c "
        "LEFT JOIN all_cons_columns cc "
        "  ON c.owner = cc.owner AND c.constraint_name = cc.constraint_name "
        "WHERE c.owner = :owner AND c.table_name = :table_name "
        "ORDER BY c.constraint_name, cc.position"
    )
    binds = {"owner": safe_owner, "table_name": safe_table}
    columns = client.execute_select(col_sql, binds=binds, max_rows=500)["rows"]
    constraints = client.execute_select(cons_sql, binds=binds, max_rows=500)["rows"]
    return {
        "owner": safe_owner,
        "table_name": safe_table,
        "column_count": len(columns),
        "columns": columns,
        "constraints": constraints,
    }


def discover_dependencies(
    client: OracleClient,
    object_name: str,
    owner: str | None = None,
) -> dict[str, Any]:
    safe_name = validate_identifier(object_name, "object_name")
    if owner:
        safe_owner = validate_identifier(owner, "owner")
        uses_sql = (
            "SELECT owner, name, type, referenced_owner, referenced_name, referenced_type "
            "FROM all_dependencies WHERE owner = :owner AND name = :name ORDER BY referenced_name"
        )
        used_by_sql = (
            "SELECT owner, name, type, referenced_owner, referenced_name, referenced_type "
            "FROM all_dependencies WHERE referenced_owner = :owner AND referenced_name = :name ORDER BY name"
        )
        binds = {"owner": safe_owner, "name": safe_name}
    else:
        uses_sql = (
            "SELECT USER AS owner, name, type, referenced_owner, referenced_name, referenced_type "
            "FROM user_dependencies WHERE name = :name ORDER BY referenced_name"
        )
        used_by_sql = (
            "SELECT owner, name, type, referenced_owner, referenced_name, referenced_type "
            "FROM all_dependencies WHERE referenced_owner = USER AND referenced_name = :name ORDER BY name"
        )
        binds = {"name": safe_name}

    return {
        "object_name": safe_name,
        "owner": owner.upper() if owner else None,
        "depends_on": client.execute_select(uses_sql, binds=binds, max_rows=200)["rows"],
        "referenced_by": client.execute_select(used_by_sql, binds=binds, max_rows=200)["rows"],
    }


def explain_sql(client: OracleClient, sql: str) -> dict[str, Any]:
    safe_sql = validate_read_only_sql(sql)
    stmt_id = f"MCP_{uuid.uuid4().hex[:12].upper()}"
    with client.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(f"EXPLAIN PLAN SET STATEMENT_ID = '{stmt_id}' FOR {safe_sql}")
            cursor.execute(
                "SELECT plan_table_output FROM TABLE(DBMS_XPLAN.DISPLAY('PLAN_TABLE', :stmt_id, 'BASIC +COST +BYTES'))",
                {"stmt_id": stmt_id},
            )
            plan_lines = [row[0] for row in cursor.fetchall()]
    return {"statement_id": stmt_id, "plan_lines": plan_lines, "plan_text": "\n".join(plan_lines)}


def analyze_query_performance(client: OracleClient, sql: str) -> dict[str, Any]:
    plan = explain_sql(client, sql)
    text_upper = plan["plan_text"].upper()
    findings: list[str] = []

    if "TABLE ACCESS FULL" in text_upper:
        findings.append("Full table scan detected (`TABLE ACCESS FULL`). Consider checking indexes or WHERE filters.")
    if "MERGE JOIN CARTESIAN" in text_upper:
        findings.append("Cartesian join detected (`MERGE JOIN CARTESIAN`). Verify join conditions.")
    if "SORT ORDER BY" in text_upper:
        findings.append("Explicit sort (`SORT ORDER BY`) detected. Check if an index matches the ORDER BY clause.")
    if not findings:
        findings.append("No common anti-patterns flagged in the basic execution plan.")

    return {
        **plan,
        "findings": findings,
    }

import re
from typing import Any
from .oracle_client import OracleClient
from .guardrails import validate_identifier

PRIVILEGE_ERROR_CODES = ("ORA-01031", "ORA-06550", "PLS-00201", "ORA-00904")


def is_privilege_error(exc: Exception) -> bool:
    message = str(exc).upper()
    return any(code in message for code in PRIVILEGE_ERROR_CODES)


def extract_select_queries(plsql_source: str) -> list[str]:
    """Extract candidate SELECT / WITH statements from PL/SQL source text."""
    pattern = re.compile(
        r"\b((?:WITH|SELECT)\b.*?;)",
        flags=re.IGNORECASE | re.DOTALL,
    )
    queries = []
    for match in pattern.finditer(plsql_source):
        stmt = " ".join(match.group(1).split())
        # Strip PL/SQL INTO clause for cleaner agent inspection
        stmt_no_into = re.sub(
            r"\bINTO\b\s+[^\s,]+(?:\s*,\s*[^\s,]+)*\s+(?=FROM\b)",
            " ",
            stmt,
            flags=re.IGNORECASE,
        )
        queries.append(stmt_no_into)
    return queries


def fetch_plsql_source_and_queries(
    client: OracleClient,
    object_name: str,
    owner: str | None = None,
) -> dict[str, Any]:
    """Fetch PL/SQL source from ALL_SOURCE / USER_SOURCE and extract embedded SELECT queries."""
    safe_name = validate_identifier(object_name, "object_name")
    if owner:
        safe_owner = validate_identifier(owner, "owner")
        sql = (
            "SELECT type, line, text FROM all_source "
            "WHERE owner = :owner AND name = :name "
            "AND type IN ('FUNCTION', 'PROCEDURE', 'PACKAGE BODY') "
            "ORDER BY type, line"
        )
        binds = {"owner": safe_owner, "name": safe_name}
    else:
        sql = (
            "SELECT type, line, text FROM user_source "
            "WHERE name = :name "
            "AND type IN ('FUNCTION', 'PROCEDURE', 'PACKAGE BODY') "
            "ORDER BY type, line"
        )
        binds = {"name": safe_name}

    with client.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, binds)
            rows = cursor.fetchall()

    if not rows:
        return {
            "source_found": False,
            "message": (
                f"No PL/SQL source visible for {owner + '.' if owner else ''}{safe_name}. "
                "The user may lack source visibility privileges; inspect accessible tables/views instead."
            ),
            "extracted_select_queries": [],
            "source": "",
        }

    source_text = "".join(row[2] for row in rows)
    extracted_queries = extract_select_queries(source_text)
    return {
        "source_found": True,
        "object_name": safe_name,
        "owner": owner.upper() if owner else None,
        "source": source_text,
        "extracted_select_queries": extracted_queries,
    }

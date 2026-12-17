import random
import string
from datetime import datetime, timedelta
from typing import Any

from .oracle_client import OracleClient
from .guardrails import validate_identifier, SQLSafetyError


def fetch_table_columns(client: OracleClient, owner: str, table_name: str) -> list[dict[str, Any]]:
    safe_owner = validate_identifier(owner, "owner")
    safe_table = validate_identifier(table_name, "table_name")
    sql = (
        "SELECT column_name, data_type, data_length, data_precision, data_scale, nullable "
        "FROM all_tab_columns "
        "WHERE owner = :owner AND table_name = :table_name "
        "ORDER BY column_id"
    )
    with client.connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(sql, {"owner": safe_owner, "table_name": safe_table})
            cols = [c[0] for c in cursor.description]
            return [dict(zip(cols, r)) for r in cursor.fetchall()]


def _mock_value(col: dict[str, Any], seed_index: int, overrides: dict[str, Any]) -> Any:
    col_name = col["COLUMN_NAME"]
    if col_name in overrides:
        return overrides[col_name]

    dtype = (col["DATA_TYPE"] or "").upper()
    length = int(col["DATA_LENGTH"] or 20)

    if "CHAR" in dtype or dtype == "CLOB":
        prefix = f"MOCK_{col_name[:6]}_{seed_index}_"
        remaining = max(0, min(length - len(prefix), 8))
        suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=remaining))
        return (prefix + suffix)[: max(1, length)]

    if dtype in {"NUMBER", "INTEGER", "FLOAT", "BINARY_FLOAT", "BINARY_DOUBLE"}:
        precision = col.get("DATA_PRECISION")
        scale = int(col.get("DATA_SCALE") or 0)
        if scale > 0:
            return round(random.uniform(1, 999), scale)
        max_val = 10000
        if precision:
            max_val = min(max_val, (10 ** int(precision)) - 1)
        return random.randint(1, max(1, max_val))

    if "DATE" in dtype or "TIMESTAMP" in dtype:
        return (datetime.utcnow() - timedelta(days=random.randint(0, 365))).strftime("%Y-%m-%d %H:%M:%S")

    return f"MOCK_{seed_index}"


def generate_mock_rows(
    columns: list[dict[str, Any]],
    row_count: int = 5,
    overrides: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    safe_overrides = {k.upper(): v for k, v in (overrides or {}).items()}
    count = max(1, min(row_count, 50))
    return [
        {col["COLUMN_NAME"]: _mock_value(col, i + 1, safe_overrides) for col in columns}
        for i in range(count)
    ]


def build_insert_sql_preview(owner: str, table_name: str, rows: list[dict[str, Any]]) -> list[str]:
    safe_owner = validate_identifier(owner, "owner")
    safe_table = validate_identifier(table_name, "table_name")
    statements = []
    for row in rows:
        cols = ", ".join(row.keys())
        vals = []
        for v in row.values():
            if v is None:
                vals.append("NULL")
            elif isinstance(v, (int, float)):
                vals.append(str(v))
            else:
                escaped = str(v).replace("'", "''")
                vals.append(f"'{escaped}'")
        statements.append(f"INSERT INTO {safe_owner}.{safe_table} ({cols}) VALUES ({', '.join(vals)});")
    return statements


def insert_mock_rows_if_allowed(
    client: OracleClient,
    owner: str,
    table_name: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    safe_owner = validate_identifier(owner, "owner")
    safe_table = validate_identifier(table_name, "table_name")

    if not client.settings.allow_mock_db_insert:
        raise SQLSafetyError(
            "Mock DB inserts are disabled (ALLOW_MOCK_DB_INSERT=false). "
            "Use the returned SQL preview or enable inserts only for non-production schemas."
        )
    if safe_owner not in client.settings.mock_allowed_schemas:
        raise SQLSafetyError(
            f"Schema {safe_owner} is not in MOCK_ALLOWED_SCHEMAS "
            f"({sorted(client.settings.mock_allowed_schemas)})."
        )

    if not rows:
        return {"inserted": 0}

    col_names = list(rows[0].keys())
    placeholders = ", ".join(f":{c}" for c in col_names)
    insert_sql = f"INSERT INTO {safe_owner}.{safe_table} ({', '.join(col_names)}) VALUES ({placeholders})"

    with client.connection() as conn:
        with conn.cursor() as cursor:
            cursor.executemany(insert_sql, rows)
        conn.commit()

    return {"inserted": len(rows), "schema": safe_owner, "table": safe_table}

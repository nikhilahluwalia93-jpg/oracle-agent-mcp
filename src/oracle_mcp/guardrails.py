import re

# Destructive or schema-altering keywords blocked across ALL operations.
BLOCKED_KEYWORDS = frozenset({
    "DELETE",
    "DROP",
    "TRUNCATE",
    "ALTER",
    "CREATE",
    "RENAME",
    "GRANT",
    "REVOKE",
    "FLASHBACK",
    "PURGE",
})

# Additional write keywords blocked specifically in read-only SELECT mode.
READ_ONLY_BLOCKED_KEYWORDS = BLOCKED_KEYWORDS | frozenset({
    "INSERT",
    "UPDATE",
    "MERGE",
    "REPLACE",
    "CALL",
    "EXEC",
    "EXECUTE",
})


class SQLSafetyError(ValueError):
    """Raised when a SQL or PL/SQL statement violates safety guardrails."""


def strip_sql_comments_and_strings(sql: str) -> str:
    """Remove SQL block comments, line comments, and quoted string literals."""
    no_block = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    no_line = re.sub(r"--[^\n]*", " ", no_block)
    no_strings = re.sub(r"'(?:''|[^'])*'", "'STR'", no_line)
    return no_strings


def validate_read_only_sql(sql: str) -> str:
    """Validate that a SQL string is a single safe SELECT or WITH query."""
    if not sql or not sql.strip():
        raise SQLSafetyError("Empty SQL query.")

    cleaned = strip_sql_comments_and_strings(sql).strip()
    if not cleaned:
        raise SQLSafetyError("SQL query contains only comments or whitespace.")

    statements = [s.strip() for s in cleaned.rstrip(";").split(";") if s.strip()]
    if len(statements) != 1:
        raise SQLSafetyError("Only a single SELECT or WITH statement is permitted.")

    tokens = set(re.findall(r"\b[A-Z0-9_$#]+\b", statements[0].upper()))
    forbidden = sorted(tokens & READ_ONLY_BLOCKED_KEYWORDS)
    if forbidden:
        raise SQLSafetyError(f"Blocked SQL operation(s) in read-only query: {forbidden}")

    first_token_match = re.match(r"^\s*([A-Z]+)", statements[0].upper())
    if not first_token_match or first_token_match.group(1) not in {"SELECT", "WITH"}:
        raise SQLSafetyError("Only SELECT or WITH (CTE) queries are allowed.")

    return sql.strip().rstrip(";")


def validate_plsql_call(plsql_block: str) -> None:
    """Block destructive DDL/DML inside PL/SQL procedure or function calls."""
    if not plsql_block or not plsql_block.strip():
        raise SQLSafetyError("Empty PL/SQL block.")

    cleaned = strip_sql_comments_and_strings(plsql_block).strip()
    tokens = set(re.findall(r"\b[A-Z0-9_$#]+\b", cleaned.upper()))
    forbidden = sorted(tokens & BLOCKED_KEYWORDS)
    if forbidden:
        raise SQLSafetyError(f"Blocked destructive operation(s) in PL/SQL call: {forbidden}")


def validate_identifier(identifier: str, label: str = "identifier") -> str:
    """Ensure Oracle schema/table/object names contain only safe identifier characters."""
    if not identifier or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_$#]*", identifier.strip()):
        raise SQLSafetyError(f"Invalid Oracle {label}: {identifier!r}")
    return identifier.strip().upper()

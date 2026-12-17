import pytest
from oracle_mcp.guardrails import (
    SQLSafetyError,
    validate_plsql_call,
    validate_read_only_sql,
)


def test_allows_simple_select():
    assert validate_read_only_sql("SELECT * FROM dual;") == "SELECT * FROM dual"


def test_allows_cte_with_comment_mentioning_drop():
    sql = "-- do not drop table\nWITH cte AS (SELECT 1 AS id FROM dual) SELECT * FROM cte"
    assert validate_read_only_sql(sql).startswith("-- do not drop table")


@pytest.mark.parametrize("bad_sql", [
    "DELETE FROM employees WHERE id = 1",
    "DROP TABLE employees",
    "TRUNCATE TABLE employees",
    "ALTER TABLE employees ADD x NUMBER",
    "SELECT 1 FROM dual; DROP TABLE employees",
    "UPDATE employees SET salary = 0",
    "INSERT INTO employees VALUES (1)",
])
def test_blocks_destructive_and_write_sql(bad_sql):
    with pytest.raises(SQLSafetyError):
        validate_read_only_sql(bad_sql)


def test_blocks_destructive_plsql():
    with pytest.raises(SQLSafetyError):
        validate_plsql_call("BEGIN EXECUTE IMMEDIATE 'TRUNCATE TABLE tmp_data'; END;")

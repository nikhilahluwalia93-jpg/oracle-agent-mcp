# Oracle Agent MCP — Tools Reference

All 14 tools exposed by `src/oracle_mcp/server.py` are grouped by workflow below.

## 1. Discovery & Read Queries
- **`list_tables(owner?, name_like?, max_rows?)`**: Lists accessible tables from `ALL_TABLES` / `USER_TABLES`.
- **`describe_table(owner, table_name)`**: Returns columns, data types, lengths, precision/scale, nullability, and constraints (`P`, `U`, `R`, `C`).
- **`execute_select(sql, max_rows?)`**: Runs a single validated `SELECT` or `WITH` query inside `SET TRANSACTION READ ONLY`.
- **`discover_dependencies(object_name, owner?)`**: Lists objects referenced by (and referencing) a table, view, procedure, function, or package via `ALL_DEPENDENCIES`.

## 2. PL/SQL Inspection & Execution
- **`get_plsql_source(object_name, owner?)`**: Fetches PL/SQL source from `ALL_SOURCE` / `USER_SOURCE` and extracts candidate `SELECT` statements.
- **`execute_function(object_name, owner?, args?)`**: Executes an Oracle function. On `ORA-01031` / `ORA-06550` privilege errors, automatically returns the source and extracted `SELECT` queries so the agent can compute the answer.
- **`execute_procedure(object_name, owner?, args?)`**: Executes an Oracle procedure with the same destructive-keyword guardrails and automatic privilege fallback.

## 3. Mock & Test Data
- **`generate_mock_data(owner, table_name, row_count?, column_overrides?)`**: Builds realistic synthetic rows and SQL `INSERT` previews with **no DB write**.
- **`insert_test_data(owner, table_name, rows)`**: Inserts approved mock rows **only** if `ALLOW_MOCK_DB_INSERT=true` AND `owner` is listed in `MOCK_ALLOWED_SCHEMAS`.

## 4. Performance & Explain Plan
- **`explain_sql(sql)`**: Validates read-only SQL, executes `EXPLAIN PLAN FOR`, and returns `DBMS_XPLAN.DISPLAY()`.
- **`analyze_query_performance(sql)`**: Runs `explain_sql` and adds automated heuristic warnings (e.g., `TABLE ACCESS FULL`, `MERGE JOIN CARTESIAN`, high cost).

## 5. Automated Testing & Reporting
- **`execute_test_scenario(scenario_name, sql, expected_rows, key_columns?)`**: Runs a read-only `SELECT` query and compares its actual rows to `expected_rows`.
- **`compare_expected_actual(expected_rows, actual_rows, key_columns?)`**: Pure in-memory diff showing missing, extra, and mismatched rows.
- **`generate_test_report(title, results, output_format?)`**: Formats one or more scenario/comparison results into a clean Markdown or JSON report.

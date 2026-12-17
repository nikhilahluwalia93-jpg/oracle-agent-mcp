from oracle_mcp.plsql_fallback import extract_select_queries, is_privilege_error


def test_detects_privilege_error():
    assert is_privilege_error(Exception("ORA-01031: insufficient privileges")) is True
    assert is_privilege_error(Exception("ORA-00942: table or view does not exist")) is False


def test_extracts_select_from_plsql_source():
    source = """
    FUNCTION get_customer_name(p_id NUMBER) RETURN VARCHAR2 IS
        v_name VARCHAR2(100);
    BEGIN
        SELECT customer_name INTO v_name FROM customers WHERE id = p_id;
        RETURN v_name;
    END;
    """
    queries = extract_select_queries(source)
    assert len(queries) == 1
    assert "SELECT customer_name" in queries[0]
    assert "INTO v_name" not in queries[0]

from oracle_mcp.testing_tools import compare_expected_actual, generate_test_report


def test_compare_expected_actual_pass():
    expected = [{"id": 1, "name": "Alice"}]
    actual = [{"ID": 1, "NAME": "Alice"}]
    result = compare_expected_actual(expected, actual, key_columns=["id"])
    assert result["passed"] is True
    assert result["missing_rows"] == []
    assert result["extra_rows"] == []
    assert result["mismatched_rows"] == []


def test_compare_expected_actual_diff():
    expected = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]
    actual = [{"id": 1, "name": "Alicia"}, {"id": 3, "name": "Charlie"}]
    result = compare_expected_actual(expected, actual, key_columns=["id"])
    assert result["passed"] is False
    assert len(result["missing_rows"]) == 1
    assert len(result["extra_rows"]) == 1
    assert len(result["mismatched_rows"]) == 1


def test_generate_test_report_markdown():
    scenario = {"scenario_name": "Smoke Check", "passed": True, "expected_count": 1, "actual_count": 1}
    report = generate_test_report("Oracle Smoke Report", [scenario], output_format="markdown")
    assert report["passed"] == 1
    assert "Smoke Check" in report["markdown"]
    assert "PASS" in report["markdown"]

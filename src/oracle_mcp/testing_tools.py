import json
from datetime import datetime, timezone
from typing import Any


def compare_expected_actual(
    expected_rows: list[dict[str, Any]],
    actual_rows: list[dict[str, Any]],
    key_columns: list[str] | None = None,
) -> dict[str, Any]:
    """Compare expected vs actual row sets, optionally keyed by key_columns."""
    norm_expected = [{k.upper(): v for k, v in r.items()} for r in expected_rows]
    norm_actual = [{k.upper(): v for k, v in r.items()} for r in actual_rows]

    if key_columns:
        keys = [k.upper() for k in key_columns]
        exp_map = {tuple(r.get(k) for k in keys): r for r in norm_expected}
        act_map = {tuple(r.get(k) for k in keys): r for r in norm_actual}

        missing = [exp_map[k] for k in exp_map if k not in act_map]
        extra = [act_map[k] for k in act_map if k not in exp_map]
        mismatched = []
        for k in exp_map:
            if k in act_map and exp_map[k] != act_map[k]:
                diffs = {
                    col: {"expected": exp_map[k].get(col), "actual": act_map[k].get(col)}
                    for col in set(exp_map[k]) | set(act_map[k])
                    if exp_map[k].get(col) != act_map[k].get(col)
                }
                mismatched.append({"key": dict(zip(keys, k)), "differences": diffs})
    else:
        exp_strs = [json.dumps(r, sort_keys=True, default=str) for r in norm_expected]
        act_strs = [json.dumps(r, sort_keys=True, default=str) for r in norm_actual]
        missing = [json.loads(s) for s in exp_strs if s not in act_strs]
        extra = [json.loads(s) for s in act_strs if s not in exp_strs]
        mismatched = []

    passed = not missing and not extra and not mismatched
    return {
        "passed": passed,
        "expected_count": len(norm_expected),
        "actual_count": len(norm_actual),
        "missing_rows": missing,
        "extra_rows": extra,
        "mismatched_rows": mismatched,
    }


def generate_test_report(
    title: str,
    scenario_results: list[dict[str, Any]],
    output_format: str = "markdown",
) -> dict[str, Any]:
    """Generate a structured Markdown or JSON test report from scenario results."""
    total = len(scenario_results)
    passed = sum(1 for r in scenario_results if r.get("passed"))
    failed = total - passed
    generated_at = datetime.now(timezone.utc).isoformat()

    summary = {
        "title": title,
        "generated_at": generated_at,
        "total_scenarios": total,
        "passed": passed,
        "failed": failed,
        "results": scenario_results,
    }

    if output_format.lower() == "json":
        return summary

    lines = [
        f"# {title}",
        f"*Generated at: {generated_at}*",
        "",
        f"**Summary:** {passed}/{total} passed, {failed} failed",
        "",
        "| Scenario | Status | Expected | Actual | Missing | Extra | Mismatched |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in scenario_results:
        status = "PASS" if r.get("passed") else "FAIL"
        name = r.get("scenario_name", "Unnamed")
        lines.append(
            f"| {name} | {status} | {r.get('expected_count', '-')} | "
            f"{r.get('actual_count', '-')} | {len(r.get('missing_rows', []))} | "
            f"{len(r.get('extra_rows', []))} | {len(r.get('mismatched_rows', []))} |"
        )

    return {**summary, "markdown": "\n".join(lines)}

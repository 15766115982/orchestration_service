#!/usr/bin/env python3
"""集成测试脚本，用于验证scheduler_service与evaluation-service的联调。

用法:
    python scripts/integration_test.py --health-check
    python scripts/integration_test.py --field-mapping
    python scripts/integration_test.py --tc TC-002
    python scripts/integration_test.py --all
    python scripts/integration_test.py --report
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

# Add parent directory to path for imports
sys.path.insert(0, "D:/claude/services/scheduler_service")

from clients.eval_client import EvalClient
from schemas import EvalRequest, EvalTestCasePayload

# Service URLs
EVAL_SERVICE_URL = "http://localhost:8000"
SCHEDULER_SERVICE_URL = "http://localhost:8002"

# Test results storage
test_results: List[Dict[str, Any]] = []
issues_found: List[Dict[str, Any]] = []


def log_issue(phase: str, description: str, details: Optional[str] = None, severity: str = "error"):
    """Log an issue found during integration testing."""
    issue = {
        "timestamp": datetime.now().isoformat(),
        "phase": phase,
        "description": description,
        "details": details,
        "severity": severity,
    }
    issues_found.append(issue)
    print(f"  [{severity.upper()}] {phase}: {description}")
    if details:
        print(f"    Details: {details}")


def log_test_result(test_name: str, passed: bool, details: Optional[str] = None):
    """Log a test result."""
    result = {
        "test_name": test_name,
        "passed": passed,
        "details": details,
        "timestamp": datetime.now().isoformat(),
    }
    test_results.append(result)
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] {test_name}")
    if details and not passed:
        print(f"    Details: {details}")


async def health_check_eval_service() -> bool:
    """Check if evaluation-service is healthy."""
    print("\n=== Health Check: evaluation-service ===")

    try:
        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL, timeout=10.0) as client:
            response = await client.get("/api/v1/evaluation/health")

            if response.status_code == 200:
                data = response.json()
                print(f"  Status: {data.get('status', 'unknown')}")
                print(f"  Version: {data.get('version', 'unknown')}")
                print(f"  Available evaluators:")
                for eval_type, metrics in data.get('evaluators', {}).items():
                    print(f"    - {eval_type}: {', '.join(metrics)}")
                log_test_result("Health Check - evaluation-service", True)
                return True
            else:
                log_issue("Health Check", f"evaluation-service returned status {response.status_code}")
                log_test_result("Health Check - evaluation-service", False, f"Status: {response.status_code}")
                return False
    except httpx.ConnectError as e:
        log_issue("Health Check", "Cannot connect to evaluation-service", str(e), "critical")
        log_test_result("Health Check - evaluation-service", False, f"Connection error: {e}")
        return False
    except Exception as e:
        log_issue("Health Check", "Unexpected error", str(e), "critical")
        log_test_result("Health Check - evaluation-service", False, f"Error: {e}")
        return False


async def test_field_mapping() -> bool:
    """Test field mapping logic."""
    print("\n=== Test: Field Mapping ===")

    all_passed = True

    # Test faithfulness field mapping
    try:
        test_case = EvalTestCasePayload(
            guid="test-001",
            user_input="解释梯度下降",
            output="梯度下降是优化算法",
            context={"retrieved_contexts": "上下文内容"},
        )
        request = EvalRequest(
            task_id="test-task-001",
            metric="faithfulness",
            test_case=test_case,
        )

        # Create client and test mapping
        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL) as http_client:
            client = EvalClient(http_client)
            batch_payload = client._map_to_batch_format(request)

            # Verify mapping
            assert batch_payload["metrics"] == ["faithfulness"], "metrics should be a list"
            assert batch_payload["test_case"]["response"] == "梯度下降是优化算法", "output -> response"
            assert "retrieved_contexts" in batch_payload["test_case"], "context -> retrieved_contexts"

            print("  Faithfulness field mapping: PASS")
            log_test_result("Field Mapping - faithfulness", True)
    except AssertionError as e:
        log_issue("Field Mapping", "Faithfulness mapping assertion failed", str(e))
        log_test_result("Field Mapping - faithfulness", False, str(e))
        all_passed = False
    except Exception as e:
        log_issue("Field Mapping", "Faithfulness mapping error", str(e))
        log_test_result("Field Mapping - faithfulness", False, str(e))
        all_passed = False

    # Test factual_correctness field mapping
    try:
        test_case = EvalTestCasePayload(
            guid="test-002",
            user_input="谁发明了电话？",
            output="贝尔发明了电话",
            context={"reference": "亚历山大·格拉汉姆·贝尔于1876年发明了电话。"},
        )
        request = EvalRequest(
            task_id="test-task-002",
            metric="factual_correctness",
            test_case=test_case,
        )

        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL) as http_client:
            client = EvalClient(http_client)
            batch_payload = client._map_to_batch_format(request)

            # Verify mapping
            assert batch_payload["metrics"] == ["factual_correctness"], "metrics should be a list"
            assert batch_payload["test_case"]["response"] == "贝尔发明了电话", "output -> response"
            assert batch_payload["test_case"]["reference"] == "亚历山大·格拉汉姆·贝尔于1876年发明了电话。", "context.reference -> reference"

            print("  Factual correctness field mapping: PASS")
            log_test_result("Field Mapping - factual_correctness", True)
    except AssertionError as e:
        log_issue("Field Mapping", "Factual correctness mapping assertion failed", str(e))
        log_test_result("Field Mapping - factual_correctness", False, str(e))
        all_passed = False
    except Exception as e:
        log_issue("Field Mapping", "Factual correctness mapping error", str(e))
        log_test_result("Field Mapping - factual_correctness", False, str(e))
        all_passed = False

    return all_passed


async def test_tc_002_faithfulness() -> bool:
    """Run TC-002: Faithfulness metric end-to-end test."""
    print("\n=== TC-002: Faithfulness End-to-End Test ===")

    test_case = EvalTestCasePayload(
        guid="tc-002-test",
        user_input="解释梯度下降算法",
        output="梯度下降是一种优化算法，用于最小化损失函数。",
        context={
            "retrieved_contexts": "梯度下降是一种用于最小化损失函数的优化算法，通过迭代更新参数来找到最优解。"
        },
    )

    request = EvalRequest(
        task_id="tc-002",
        metric="faithfulness",
        test_case=test_case,
    )

    try:
        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL, timeout=120.0) as http_client:
            client = EvalClient(http_client)
            response = await client.evaluate(request)

        # Verify response
        assert response.task_id == "tc-002", "Task ID mismatch"
        assert response.metric == "faithfulness", "Metric mismatch"
        assert 0.0 <= response.score <= 1.0, f"Score out of range: {response.score}"
        assert response.reason is not None, "Reason should not be None"
        assert response.model_used is not None, "Model used should not be None"
        assert response.eval_duration_ms is not None, "Duration should not be None"
        assert response.eval_duration_ms >= 0, "Duration should be non-negative"

        print(f"  Score: {response.score}")
        print(f"  Reason: {response.reason[:100]}...")
        print(f"  Model: {response.model_used}")
        print(f"  Duration: {response.eval_duration_ms}ms")

        log_test_result("TC-002: Faithfulness E2E", True)
        return True
    except AssertionError as e:
        log_issue("TC-002", "Assertion failed", str(e))
        log_test_result("TC-002: Faithfulness E2E", False, str(e))
        return False
    except Exception as e:
        log_issue("TC-002", "Test execution error", str(e))
        log_test_result("TC-002: Faithfulness E2E", False, str(e))
        return False


async def test_tc_003_factual_correctness() -> bool:
    """Run TC-003: Factual correctness metric end-to-end test."""
    print("\n=== TC-003: Factual Correctness End-to-End Test ===")

    test_case = EvalTestCasePayload(
        guid="tc-003-test",
        user_input="国产和进口乙肝疫苗有什么区别？",
        output="国产和进口乙肝疫苗在安全性上没有差异。",
        context={
            "reference": "国产和进口乙肝疫苗在安全性有效性上完全相同，均可放心使用。"
        },
    )

    request = EvalRequest(
        task_id="tc-003",
        metric="factual_correctness",
        test_case=test_case,
    )

    try:
        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL, timeout=120.0) as http_client:
            client = EvalClient(http_client)
            response = await client.evaluate(request)

        # Verify response
        assert response.task_id == "tc-003", "Task ID mismatch"
        assert response.metric == "factual_correctness", "Metric mismatch"
        assert 0.0 <= response.score <= 1.0, f"Score out of range: {response.score}"
        assert response.reason is not None, "Reason should not be None"
        assert response.model_used is not None, "Model used should not be None"
        assert response.eval_duration_ms is not None, "Duration should not be None"

        print(f"  Score: {response.score}")
        print(f"  Reason: {response.reason[:100]}...")
        print(f"  Model: {response.model_used}")
        print(f"  Duration: {response.eval_duration_ms}ms")

        log_test_result("TC-003: Factual Correctness E2E", True)
        return True
    except AssertionError as e:
        log_issue("TC-003", "Assertion failed", str(e))
        log_test_result("TC-003: Factual Correctness E2E", False, str(e))
        return False
    except Exception as e:
        log_issue("TC-003", "Test execution error", str(e))
        log_test_result("TC-003: Factual Correctness E2E", False, str(e))
        return False


async def test_error_handling() -> bool:
    """Test error handling scenarios."""
    print("\n=== Test: Error Handling ===")

    all_passed = True

    # Test 1: Invalid metric
    try:
        test_case = EvalTestCasePayload(
            guid="error-test-1",
            user_input="Test input",
            output="Test output",
            context={},
        )
        request = EvalRequest(
            task_id="error-test-invalid-metric",
            metric="invalid_metric_xyz",
            test_case=test_case,
        )

        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL, timeout=30.0) as http_client:
            client = EvalClient(http_client)
            try:
                await client.evaluate(request)
                log_issue("Error Handling", "Invalid metric should have raised an error")
                log_test_result("Error Handling - Invalid Metric", False, "Should have raised error")
                all_passed = False
            except RuntimeError:
                print("  Invalid metric correctly rejected: PASS")
                log_test_result("Error Handling - Invalid Metric", True)
    except Exception as e:
        log_issue("Error Handling", "Invalid metric test error", str(e))
        log_test_result("Error Handling - Invalid Metric", False, str(e))
        all_passed = False

    # Test 2: Missing required fields
    try:
        # Create a batch payload manually with missing fields
        async with httpx.AsyncClient(base_url=EVAL_SERVICE_URL, timeout=30.0) as client:
            response = await client.post(
                "/api/v1/evaluation/batch",
                json={
                    "task_id": "error-test-missing-fields",
                    "metrics": ["faithfulness"],
                    "test_case": {
                        # Missing required "response" field
                        "user_input": "Test"
                    }
                }
            )
            if response.status_code == 422:
                print("  Missing required fields correctly rejected: PASS")
                log_test_result("Error Handling - Missing Fields", True)
            else:
                log_issue("Error Handling", f"Expected 422, got {response.status_code}")
                log_test_result("Error Handling - Missing Fields", False, f"Status: {response.status_code}")
                all_passed = False
    except Exception as e:
        log_issue("Error Handling", "Missing fields test error", str(e))
        log_test_result("Error Handling - Missing Fields", False, str(e))
        all_passed = False

    return all_passed


async def run_all_tests() -> bool:
    """Run all integration tests."""
    print("\n" + "=" * 60)
    print("STARTING INTEGRATION TESTS")
    print("=" * 60)

    all_passed = True

    # Health check first
    if not await health_check_eval_service():
        print("\n!!! Health check failed, aborting tests !!!")
        return False

    # Field mapping tests
    if not await test_field_mapping():
        all_passed = False

    # End-to-end tests
    if not await test_tc_002_faithfulness():
        all_passed = False

    if not await test_tc_003_factual_correctness():
        all_passed = False

    # Error handling tests
    if not await test_error_handling():
        all_passed = False

    return all_passed


def generate_report(output_dir: str = "D:/claude/services/联调/log"):
    """Generate test report."""
    print("\n" + "=" * 60)
    print("GENERATING REPORT")
    print("=" * 60)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # Generate test report
    report_path = f"{output_dir}/test_report_{timestamp}.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 联调测试报告\n\n")
        f.write(f"**生成时间**: {datetime.now().isoformat()}\n\n")

        # Summary
        total_tests = len(test_results)
        passed_tests = sum(1 for r in test_results if r["passed"])
        failed_tests = total_tests - passed_tests

        f.write("## 测试摘要\n\n")
        f.write(f"- **总测试数**: {total_tests}\n")
        f.write(f"- **通过**: {passed_tests}\n")
        f.write(f"- **失败**: {failed_tests}\n")
        f.write(f"- **通过率**: {passed_tests/total_tests*100:.1f}%\n\n" if total_tests > 0 else "- **通过率**: N/A\n\n")

        # Test results
        f.write("## 测试结果详情\n\n")
        f.write("| 测试名称 | 状态 | 详情 |\n")
        f.write("|---------|------|------|\n")
        for result in test_results:
            status = "PASS" if result["passed"] else "FAIL"
            details = result.get("details", "") or ""
            f.write(f"| {result['test_name']} | {status} | {details} |\n")

        f.write("\n")

    print(f"  Test report saved to: {report_path}")

    # Generate issues report
    issues_path = f"{output_dir}/issues_{timestamp}.md"
    with open(issues_path, "w", encoding="utf-8") as f:
        f.write("# 联调问题清单\n\n")
        f.write(f"**生成时间**: {datetime.now().isoformat()}\n\n")

        if issues_found:
            f.write(f"**发现问题数**: {len(issues_found)}\n\n")
            f.write("| 时间 | 阶段 | 严重程度 | 问题描述 | 详情 |\n")
            f.write("|------|------|----------|----------|------|\n")
            for issue in issues_found:
                f.write(f"| {issue['timestamp']} | {issue['phase']} | {issue['severity']} | {issue['description']} | {issue.get('details', '')} |\n")
        else:
            f.write("**未发现任何问题**\n")

    print(f"  Issues report saved to: {issues_path}")

    # Also write to the main issues.md
    main_issues_path = f"{output_dir}/issues.md"
    with open(main_issues_path, "w", encoding="utf-8") as f:
        f.write("# 联调问题清单\n\n")
        f.write(f"**更新时间**: {datetime.now().isoformat()}\n\n")

        if issues_found:
            f.write(f"**发现问题数**: {len(issues_found)}\n\n")
            for i, issue in enumerate(issues_found, 1):
                f.write(f"## 问题 {i}\n\n")
                f.write(f"- **阶段**: {issue['phase']}\n")
                f.write(f"- **严重程度**: {issue['severity']}\n")
                f.write(f"- **描述**: {issue['description']}\n")
                if issue.get('details'):
                    f.write(f"- **详情**: {issue['details']}\n")
                f.write(f"- **时间**: {issue['timestamp']}\n\n")
        else:
            f.write("**未发现任何问题**\n\n")

    print(f"  Main issues file updated: {main_issues_path}")

    return report_path, issues_path


def main():
    parser = argparse.ArgumentParser(description="Integration test for scheduler_service and evaluation-service")
    parser.add_argument("--health-check", action="store_true",
                       help="Check evaluation-service health")
    parser.add_argument("--field-mapping", action="store_true",
                       help="Test field mapping logic")
    parser.add_argument("--tc", choices=["TC-002", "TC-003"],
                       help="Run specific test case")
    parser.add_argument("--error-tests", action="store_true",
                       help="Run error handling tests")
    parser.add_argument("--all", action="store_true",
                       help="Run all tests")
    parser.add_argument("--report", action="store_true",
                       help="Generate test report")

    args = parser.parse_args()

    if not any([args.health_check, args.field_mapping, args.tc, args.error_tests, args.all, args.report]):
        parser.print_help()
        return 1

    async def run():
        if args.health_check:
            success = await health_check_eval_service()
            return 0 if success else 1

        if args.field_mapping:
            success = await test_field_mapping()
            return 0 if success else 1

        if args.tc == "TC-002":
            # Ensure health first
            if not await health_check_eval_service():
                return 1
            success = await test_tc_002_faithfulness()
            return 0 if success else 1

        if args.tc == "TC-003":
            # Ensure health first
            if not await health_check_eval_service():
                return 1
            success = await test_tc_003_factual_correctness()
            return 0 if success else 1

        if args.error_tests:
            # Ensure health first
            if not await health_check_eval_service():
                return 1
            success = await test_error_handling()
            return 0 if success else 1

        if args.all:
            success = await run_all_tests()
            generate_report()
            return 0 if success else 1

        if args.report:
            generate_report()
            return 0

        return 0

    return asyncio.run(run())


if __name__ == "__main__":
    sys.exit(main())

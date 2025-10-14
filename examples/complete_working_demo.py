"""Complete Helix demonstration script."""

from __future__ import annotations

import os
from pathlib import Path

from helix.llm.proper_testing import test_anthropic_connection
from helix.testing.python_tester import CodeTestSuite, PythonCodeTester
from helix.utils.proper_logging import get_logger, setup_logging


def configure_logging() -> None:
    log_dir = Path.home() / ".helix" / "logs"
    setup_logging(level="INFO", log_file=log_dir / "demo.log", console=True)


def run_llm_check() -> None:
    logger = get_logger("examples.demo", component="llm-check")
    result = test_anthropic_connection()
    if result.success:
        logger.info(
            "Anthropic connectivity established",
            extra={
                "provider": result.provider,
                "status": result.status_code,
                "preview": result.response_preview,
                "latency_ms": f"{result.response_time_ms:.0f}",
            },
        )
    else:
        logger.warning(
            "Anthropic connectivity failed",
            extra={
                "error": result.error_message,
                "error_type": result.error_type,
                "status": result.status_code,
            },
        )


def run_python_tester() -> None:
    logger = get_logger("examples.demo", component="python-tester")
    tester = PythonCodeTester(timeout=5)

    user_code = """
def add(a, b):
    return a + b
"""

    assertions = [
        "assert add(1, 1) == 2",
        "assert add(-1, 1) == 0",
    ]

    result = tester.test_code_with_assertions(user_code, assertions, test_id="addition")
    if result.passed:
        logger.info("Custom assertions passed", extra={"stdout": result.stdout.strip()})
    else:
        logger.error(
            "Assertions failed",
            extra={
                "stderr": result.stderr.strip(),
                "error": result.error_message,
            },
        )

    suite = CodeTestSuite(code=user_code)
    suite.test_cases.extend(tester.generate_basic_tests(user_code))
    suite = tester.run_test_suite(suite)
    logger.info(
        "Auto-generated suite complete",
        extra={
            "total": len(suite.results),
            "pass_rate": f"{suite.pass_rate:.1f}",
        },
    )


def main() -> None:
    configure_logging()
    logger = get_logger("examples.demo")

    logger.info("Starting Helix demonstration")
    run_python_tester()

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if api_key:
        run_llm_check()
    else:
        logger.info("Skipping Anthropic connectivity test", extra={"reason": "no API key"})

    logger.info("Demo complete")


if __name__ == "__main__":
    main()

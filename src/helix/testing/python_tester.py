"""Lightweight Python testing utilities for Helix."""

from __future__ import annotations

import ast
import subprocess
import sys
import textwrap
import time
from dataclasses import dataclass, field
from typing import List, Optional, Sequence


@dataclass(slots=True)
class TestResult:
    """Represents the outcome of executing a single test case."""

    test_id: str
    passed: bool
    stdout: str
    stderr: str
    execution_time_ms: float
    error_message: Optional[str] = None
    returncode: Optional[int] = None


@dataclass(slots=True)
class CodeTestSuite:
    """Collection of test cases for a given source snippet."""

    code: str
    test_cases: List[str] = field(default_factory=list)
    results: List[TestResult] = field(default_factory=list)

    @property
    def pass_rate(self) -> float:
        if not self.results:
            return 0.0
        passed = sum(1 for result in self.results if result.passed)
        return (passed / len(self.results)) * 100.0


class PythonCodeTester:
    """Execute Python code snippets inside isolated subprocesses."""

    def __init__(self, timeout: int = 10, python_executable: Optional[str] = None):
        self.timeout = timeout
        self.python_executable = python_executable or sys.executable

    def validate_syntax(self, code: str) -> None:
        """Raise :class:`SyntaxError` if the provided code is invalid."""

        compile(code, "<helix-test>", "exec")

    def run_code(self, code: str, *, test_id: str = "code") -> TestResult:
        """Execute ``code`` and return the :class:`TestResult`."""

        return self._execute(code, test_id=test_id)

    def test_code_with_assertions(
        self,
        code: str,
        assertions: Sequence[str],
        *,
        test_id: Optional[str] = None,
    ) -> TestResult:
        """Run ``code`` followed by ``assertions`` inside a subprocess."""

        snippet = "\n".join(assertions)
        combined = f"{code}\n\n{snippet}\n"
        return self._execute(combined, test_id=test_id or "assertion-test")

    def generate_basic_tests(self, code: str) -> List[str]:
        """Generate smoke tests for functions that take no required args."""

        try:
            tree = ast.parse(code)
        except SyntaxError:
            return []

        tests: List[str] = []
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                if node.args.posonlyargs:
                    continue
                required_defaults = len(node.args.defaults)
                positional_required = max(len(node.args.args) - required_defaults, 0)
                kwonly_required = sum(1 for default in node.args.kw_defaults if default is None)
                if node.args.vararg or node.args.kwarg:
                    continue
                if positional_required > 0 or kwonly_required > 0:
                    continue
                test_source = textwrap.dedent(
                    f"""
                    {code}

                    print('AUTO:{node.name}', {node.name}())
                    """
                )
                tests.append(test_source)
        return tests

    def run_test_suite(self, suite: CodeTestSuite) -> CodeTestSuite:
        """Execute all test cases in ``suite`` and populate results."""

        results: List[TestResult] = []
        for index, test_case in enumerate(suite.test_cases, start=1):
            test_id = f"test-{index:02d}"
            results.append(self._execute(test_case, test_id=test_id))
        suite.results = results
        return suite

    def _execute(self, code: str, *, test_id: str) -> TestResult:
        try:
            self.validate_syntax(code)
        except SyntaxError as exc:
            return TestResult(
                test_id=test_id,
                passed=False,
                stdout="",
                stderr=str(exc),
                execution_time_ms=0.0,
                error_message=str(exc),
                returncode=None,
            )

        start = time.perf_counter()
        try:
            completed = subprocess.run(
                [self.python_executable, "-c", code],
                capture_output=True,
                text=True,
                timeout=self.timeout,
                check=False,
            )
            elapsed = (time.perf_counter() - start) * 1000
        except subprocess.TimeoutExpired as exc:
            elapsed = (time.perf_counter() - start) * 1000
            stdout = exc.stdout or ""
            stderr = exc.stderr or ""
            return TestResult(
                test_id=test_id,
                passed=False,
                stdout=stdout,
                stderr=stderr,
                execution_time_ms=elapsed,
                error_message=f"Timeout after {self.timeout} seconds",
                returncode=None,
            )
        except OSError as exc:
            elapsed = (time.perf_counter() - start) * 1000
            return TestResult(
                test_id=test_id,
                passed=False,
                stdout="",
                stderr=str(exc),
                execution_time_ms=elapsed,
                error_message=str(exc),
                returncode=None,
            )

        passed = completed.returncode == 0
        error_message = None if passed else (completed.stderr.strip() or f"Process exited with {completed.returncode}")
        return TestResult(
            test_id=test_id,
            passed=passed,
            stdout=completed.stdout,
            stderr=completed.stderr,
            execution_time_ms=elapsed,
            error_message=error_message,
            returncode=completed.returncode,
        )


def _demo() -> None:
    tester = PythonCodeTester(timeout=5)
    sample_code = textwrap.dedent(
        """
        def say_hello() -> str:
            return "hello"
        """
    )

    assertions = ["assert say_hello() == 'hello'"]
    result = tester.test_code_with_assertions(sample_code, assertions, test_id="demo")

    print("Demo passed" if result.passed else "Demo failed")
    if not result.passed:
        print(result.stderr)


if __name__ == "__main__":
    _demo()

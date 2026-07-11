"""Reviewer agent."""

from dataclasses import dataclass

from agents.base_agent import BaseAgent
from tools import Workspace


@dataclass
class ReviewResult:
    passed: bool
    feedback: str
    raw_output: str


class ReviewerAgent(BaseAgent):
    role = "reviewer"
    system_prompt = (
        "You are a review agent. You do not just trust the coder's own "
        "assessment -- you actually run the test suite and report facts."
    )

    def __init__(self, backend, workspace: Workspace, verbose: bool = True):
        super().__init__(backend, verbose)
        self.workspace = workspace

    def review(self, task: str) -> ReviewResult:
        # A brief note from the backend (e.g. a static-check comment). The
        # real verdict below comes from actually executing the tests, not
        # from asking the model whether its own code is correct.
        self._ask(task)

        test_result = self.workspace.run_tests()

        if test_result.passed:
            self.log(f"tests PASSED ({test_result.summary})")
            feedback = "All tests passed."
        else:
            self.log(f"tests FAILED ({test_result.summary})")
            feedback = (
                "Tests failed. Pytest output:\n" + test_result.raw_output.strip()
            )

        return ReviewResult(
            passed=test_result.passed,
            feedback=feedback,
            raw_output=test_result.raw_output,
        )

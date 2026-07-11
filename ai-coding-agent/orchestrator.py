"""Orchestrator: the state machine coordinating planner, coder, and reviewer."""

from dataclasses import dataclass, field

from agents.coder import CoderAgent
from agents.planner import PlannerAgent
from agents.reviewer import ReviewerAgent
from llm_backend import LLMBackend
from tools import Workspace


@dataclass
class IterationLog:
    iteration: int
    files_written: list
    passed: bool
    feedback: str


@dataclass
class RunResult:
    success: bool
    iterations: list = field(default_factory=list)
    workspace_root: str = ""


class Orchestrator:
    def __init__(
        self,
        backend: LLMBackend,
        workspace_root: str,
        max_iterations: int = 3,
        verbose: bool = True,
    ):
        self.workspace = Workspace(workspace_root)
        self.planner = PlannerAgent(backend, verbose)
        self.coder = CoderAgent(backend, self.workspace, verbose)
        self.reviewer = ReviewerAgent(backend, self.workspace, verbose)
        self.max_iterations = max_iterations
        self.verbose = verbose

    def _log(self, message: str) -> None:
        if self.verbose:
            print(f"[orchestrator] {message}")

    def run(self, task: str) -> RunResult:
        self._log(f"task: {task}")
        self._log("--- PLAN ---")
        plan = self.planner.plan(task)

        feedback = None
        result = RunResult(success=False, workspace_root=str(self.workspace.root))

        for i in range(1, self.max_iterations + 1):
            self._log(f"--- ITERATION {i}/{self.max_iterations}: CODE ---")
            files = self.coder.write_code(task, plan, feedback)

            self._log(f"--- ITERATION {i}/{self.max_iterations}: REVIEW ---")
            review = self.reviewer.review(task)

            result.iterations.append(
                IterationLog(
                    iteration=i,
                    files_written=files,
                    passed=review.passed,
                    feedback=review.feedback,
                )
            )

            if review.passed:
                self._log(f"SUCCESS after {i} iteration(s).")
                result.success = True
                return result

            feedback = review.feedback
            self._log("review failed; feeding feedback back to coder.")

        self._log(f"STOPPED: max_iterations ({self.max_iterations}) reached without success.")
        return result

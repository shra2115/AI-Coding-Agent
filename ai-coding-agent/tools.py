"""
Sandboxed tools shared by all agents.

The core principle: LLM output is untrusted input, so path/command safety is
enforced here in code, not left to an agent's "judgment". Every path is
resolved against a single workspace root; anything that would escape it is
rejected.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path


class SandboxViolation(Exception):
    """Raised when a tool call would touch something outside the workspace."""


@dataclass
class TestRunResult:
    passed: bool
    summary: str
    raw_output: str


class Workspace:
    """All file/shell/test operations for one agent run go through here."""

    def __init__(self, root: str):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    # -- path safety ------------------------------------------------------

    def _resolve(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        if self.root not in candidate.parents and candidate != self.root:
            raise SandboxViolation(
                f"Path '{relative_path}' resolves outside the workspace root."
            )
        return candidate

    # -- file tools ---------------------------------------------------------

    def write_file(self, relative_path: str, content: str) -> None:
        path = self._resolve(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)

    def read_file(self, relative_path: str) -> str:
        path = self._resolve(relative_path)
        return path.read_text()

    def list_files(self) -> list:
        return sorted(
            str(p.relative_to(self.root))
            for p in self.root.rglob("*")
            if p.is_file()
        )

    # -- shell / test tools -------------------------------------------------

    def run_shell(self, command: list, timeout: int = 30) -> subprocess.CompletedProcess:
        """
        Run a command with cwd pinned to the workspace root. `command` must
        be a list (no shell=True), avoiding shell-injection footguns.
        """
        return subprocess.run(
            command,
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    def run_tests(self) -> TestRunResult:
        proc = self.run_shell(["python3", "-m", "pytest", "-q", "--tb=short"])
        output = proc.stdout + "\n" + proc.stderr
        passed = proc.returncode == 0
        summary_line = next(
            (line for line in output.splitlines()[::-1] if line.strip()),
            "(no output)",
        )
        return TestRunResult(passed=passed, summary=summary_line, raw_output=output)

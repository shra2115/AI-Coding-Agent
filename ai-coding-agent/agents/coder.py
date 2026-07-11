"""Coder agent."""

import re

from agents.base_agent import BaseAgent
from tools import Workspace


class CoderAgent(BaseAgent):
    role = "coder"
    system_prompt = (
        "You are a coding agent. Given a task, a plan, and optional review "
        "feedback from a previous attempt, write a solution file and a "
        "pytest test file. Respond with fenced code blocks labeled with "
        "the target filename."
    )

    def __init__(self, backend, workspace: Workspace, verbose: bool = True):
        super().__init__(backend, verbose)
        self.workspace = workspace

    def write_code(self, task: str, plan: list, feedback: str = None) -> list:
        prompt = task + "\n\nPlan:\n" + "\n".join(plan)
        if feedback:
            prompt += f"\n\nPrevious attempt failed review. Feedback:\n{feedback}"

        raw = self._ask(prompt)
        files = self._parse_code_blocks(raw)

        for filename, content in files.items():
            self.workspace.write_file(filename, content)
            self.log(f"wrote {filename} ({len(content.splitlines())} lines)")

        return list(files.keys())

    @staticmethod
    def _parse_code_blocks(raw: str) -> dict:
        """
        Parses ```filename\n...code...\n``` blocks into {filename: content}.
        Falls back to solution.py if no filename label is present.
        """
        pattern = re.compile(r"```(\S+)?\n(.*?)```", re.DOTALL)
        files = {}
        for match in pattern.finditer(raw):
            filename = match.group(1) or "solution.py"
            content = match.group(2)
            files[filename] = content
        if not files:
            files["solution.py"] = raw
        return files

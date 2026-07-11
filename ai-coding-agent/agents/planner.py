"""Planner agent."""

from agents.base_agent import BaseAgent


class PlannerAgent(BaseAgent):
    role = "planner"
    system_prompt = (
        "You are a planning agent. Given a coding task, break it into a "
        "short ordered list of concrete implementation steps. Do not write "
        "code yourself."
    )

    def plan(self, task: str) -> list:
        raw = self._ask(task)
        steps = [
            line.strip()
            for line in raw.splitlines()
            if line.strip()
        ]
        self.log(f"produced {len(steps)} step(s):")
        for step in steps:
            self.log(f"  {step}")
        return steps

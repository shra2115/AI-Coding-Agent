"""Shared base class for all agents."""

from llm_backend import LLMBackend


class BaseAgent:
    role: str = "base"
    system_prompt: str = "You are a helpful agent."

    def __init__(self, backend: LLMBackend, verbose: bool = True):
        self.backend = backend
        self.verbose = verbose

    def _ask(self, prompt: str) -> str:
        return self.backend.complete(
            role=self.role, system=self.system_prompt, prompt=prompt
        )

    def log(self, message: str) -> None:
        if self.verbose:
            print(f"[{self.role}] {message}")

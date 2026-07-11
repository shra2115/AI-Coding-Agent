#!/usr/bin/env python3
"""
CLI entry point for the AI coding agent system.

Usage:
    python3 run.py "write a function that reverses a string"
    python3 run.py "write fizzbuzz" --workspace ./workspace/fizzbuzz --max-iterations 3

Runs fully offline using MockLLMBackend -- no API key required.
"""

import argparse
import shutil
import sys
from pathlib import Path

from llm_backend import MockLLMBackend
from orchestrator import Orchestrator


def main():
    parser = argparse.ArgumentParser(description="AI coding agent system")
    parser.add_argument("task", help="Natural-language coding task")
    parser.add_argument(
        "--workspace",
        default="./workspace/run",
        help="Directory the agents will write files into (cleared on start)",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=3,
        help="Max plan/code/review cycles before giving up",
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Suppress per-agent log lines"
    )
    args = parser.parse_args()

    workspace_path = Path(args.workspace)
    if workspace_path.exists():
        shutil.rmtree(workspace_path)

    backend = MockLLMBackend()
    orchestrator = Orchestrator(
        backend=backend,
        workspace_root=str(workspace_path),
        max_iterations=args.max_iterations,
        verbose=not args.quiet,
    )

    result = orchestrator.run(args.task)

    solution_path = workspace_path / "solution.py"
    is_fallback_stub = (
        solution_path.exists()
        and "MockLLMBackend has no template" in solution_path.read_text()
    )

    print("\n" + "=" * 60)
    if is_fallback_stub:
        print(
            "NOTE: MockLLMBackend has no template for this task. The "
            "'solution.py' it wrote deliberately raises NotImplementedError, "
            "and the tests correctly confirm that. This demonstrates the "
            "pipeline running end-to-end, not a real solution to your task. "
            "Implement RealLLMBackend for open-ended tasks."
        )
    print(f"RESULT: {'SUCCESS' if result.success else 'FAILED'}")
    print(f"Workspace: {result.workspace_root}")
    print(f"Iterations used: {len(result.iterations)}")
    for it in result.iterations:
        status = "PASS" if it.passed else "FAIL"
        print(f"  iteration {it.iteration}: {status} -- files: {it.files_written}")
    print("=" * 60)

    sys.exit(0 if result.success else 1)


if __name__ == "__main__":
    main()

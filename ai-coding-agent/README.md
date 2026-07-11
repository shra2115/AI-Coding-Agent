# AI Coding Agent System

A multi-agent system (Orchestrator + Planner + Coder + Reviewer) that takes a
natural-language coding task, plans it, writes code and tests, runs the
tests, and iterates on failures — all in a sandboxed workspace.

Runs **fully offline, no API key required**. See `DESIGN.md` for the
architecture and reasoning behind it.

## Quick start

```bash
python3 run.py "write a function that reverses a string"
```

You'll see each agent's steps logged, followed by a summary:

```
[orchestrator] task: write a function that reverses a string
[orchestrator] --- PLAN ---
[planner] produced 3 step(s): ...
[orchestrator] --- ITERATION 1/3: CODE ---
[coder] wrote solution.py (3 lines)
[coder] wrote test_solution.py (10 lines)
[orchestrator] --- ITERATION 1/3: REVIEW ---
[reviewer] tests FAILED (2 failed, 1 passed in 0.02s)
[orchestrator] review failed; feeding feedback back to coder.
[orchestrator] --- ITERATION 2/3: CODE ---
[coder] wrote solution.py (2 lines)
[orchestrator] --- ITERATION 2/3: REVIEW ---
[reviewer] tests PASSED (3 passed in 0.01s)
[orchestrator] SUCCESS after 2 iteration(s).
```

That example is deliberately built to fail once and self-correct, to
demonstrate the review → feedback → recode loop, not just the happy path.

## Other demo tasks

The offline `MockLLMBackend` recognizes these task patterns out of the box:

```bash
python3 run.py "write fizzbuzz"
python3 run.py "check if a string is a palindrome"
python3 run.py "compute a factorial"
python3 run.py "check if a number is prime"
python3 run.py "add two numbers"
```

Anything outside these patterns falls back to a clearly-labeled stub (see
"Extending to real tasks" below) — the pipeline still runs end-to-end, but
`run.py` will print a note that no real solution was generated.

## CLI options

```bash
python3 run.py "<task>" \
    --workspace ./workspace/my_run \   # where files are written (cleared on start)
    --max-iterations 3 \               # cap on plan/code/review cycles
    --quiet                            # suppress per-agent log lines
```

## Project layout

```
ai-coding-agent/
├── DESIGN.md            # architecture & design rationale
├── README.md             # this file
├── run.py                # CLI entry point
├── orchestrator.py       # state machine: plan -> code -> review -> retry
├── llm_backend.py        # LLMBackend interface + MockLLMBackend + RealLLMBackend stub
├── tools.py               # sandboxed file/shell/test tools
├── agents/
│   ├── base_agent.py
│   ├── planner.py
│   ├── coder.py
│   └── reviewer.py
└── workspace/              # scratch dir agents write into (created at runtime)
```

## Extending to real tasks (plugging in a real LLM)

Everything in this system talks to the `LLMBackend` interface
(`llm_backend.py`), not to a specific provider. To move past the demo
templates:

1. Implement `RealLLMBackend.complete()` in `llm_backend.py` to call an LLM
   provider of your choice (any SDK/API).
2. In `run.py`, swap `MockLLMBackend()` for `RealLLMBackend()`.

No other file needs to change — the orchestrator, agents, and tools are
already backend-agnostic. (No API key is configured in this environment by
design; this repo ships as a runnable offline demo plus the exact seam
where real model access plugs in.)

## Design notes

- **Sandboxing**: all file/shell access goes through `tools.Workspace`,
  which resolves every path against a single root and refuses to escape it.
- **Bounded iteration**: the orchestrator never loops forever — it stops at
  `--max-iterations` regardless of pass/fail.
- **Real verification, not self-report**: the Reviewer actually runs
  `pytest`; it doesn't just ask the model whether its own code is correct.

See `DESIGN.md` for the full architecture, extension points, and known
limitations.

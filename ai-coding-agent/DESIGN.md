# AI Coding Agent System — Design Document

## 1. Goal

Given a natural-language coding task, autonomously produce working, tested code
by coordinating multiple specialized agents rather than relying on a single
monolithic prompt. The system should:

- Break a task into a plan
- Write code and tests to a sandboxed workspace
- Run the tests and review the result
- Iterate (re-plan / re-code) on failure, up to a bounded number of attempts
- Be backend-agnostic: the LLM that powers each agent is a swappable component

## 2. Why multi-agent instead of one big prompt?

A single "write code for X" call has no built-in way to check its own work.
Splitting responsibilities gives each step a narrow, verifiable job and creates
natural checkpoints where the system can catch and correct mistakes:

| Agent      | Responsibility                              | Verifiable output              |
|------------|----------------------------------------------|---------------------------------|
| Planner    | Turn the task into ordered steps              | A step list                     |
| Coder      | Turn a step list (+ feedback) into files      | Files on disk                   |
| Reviewer   | Run tests / static checks on those files      | Pass/fail + structured feedback |
| Orchestrator | Route work between the above, enforce limits | Final status + iteration log    |

This mirrors how a human team works: someone scopes the task, someone
implements it, someone else checks it, and the loop repeats until it's right.

## 3. Architecture

```
                     ┌───────────────────┐
                     │    Orchestrator     │
                     │  (state machine)    │
                     └─────────┬───────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                 ▼
        ┌───────────┐   ┌────────────┐   ┌──────────────┐
        │  Planner   │   │   Coder     │   │   Reviewer    │
        │  Agent     │──▶│   Agent     │──▶│   Agent       │
        └───────────┘   └────────────┘   └──────┬───────┘
              ▲                                   │
              └──────────── feedback loop ─────────┘

        All agents call out to a shared LLMBackend interface
        and operate on a shared, sandboxed Workspace via Tools.
```

### 3.1 Orchestrator (state machine)

States: `PLAN → CODE → REVIEW → (DONE | CODE with feedback) → ... → STOPPED`

Pseudocode:

```
plan = planner.plan(task)
feedback = None
for i in range(max_iterations):
    files = coder.write_code(task, plan, feedback)
    result = reviewer.review(workspace)
    log(i, files, result)
    if result.passed:
        return SUCCESS
    feedback = result.feedback
return FAILURE (max iterations exhausted)
```

Stopping conditions:
- Reviewer reports `passed=True` → success
- `max_iterations` reached → stop and report the last known state (never loop
  forever)
- A tool call raises a fatal error (e.g. sandbox violation) → stop immediately

### 3.2 Shared workspace & sandboxing

All file and shell operations go through `tools.py`, which resolves every
path against a single workspace root and refuses to touch anything outside
it. This is the same principle a real coding agent needs: the LLM's output is
untrusted input, so the *tools* — not the agent's judgment — enforce the
boundary.

### 3.3 LLM backend interface

```python
class LLMBackend(ABC):
    def complete(self, *, role: str, system: str, prompt: str) -> str: ...
```

Every agent only talks to this interface, never to a specific provider SDK.
Two implementations are provided:

- `MockLLMBackend` — deterministic, offline, no API key required. Used by
  default so the whole pipeline runs out of the box. Recognizes a handful of
  demo task patterns (reverse a string, FizzBuzz, palindrome check, factorial,
  prime check, sum of two numbers) and — for one of them — deliberately
  returns a buggy first attempt so the reviewer→feedback→recode loop has
  something real to demonstrate.
- `RealLLMBackend` (stub) — shows exactly where to plug in a real model
  client. Left unimplemented on purpose per project constraints (no API keys
  in this environment); swapping it in is a single-method change and nothing
  else in the system needs to know.

### 3.4 Tools available to agents

| Tool          | Purpose                                      |
|---------------|-----------------------------------------------|
| `read_file`   | Read a file from the workspace                |
| `write_file`  | Write/overwrite a file in the workspace       |
| `list_files`  | List workspace contents                       |
| `run_shell`   | Run a whitelisted-ish shell command in the sandbox |
| `run_tests`   | Run `pytest` against the workspace and capture structured results |

### 3.5 Message / task schema

```python
@dataclass
class PlanStep:
    id: int
    description: str

@dataclass
class ReviewResult:
    passed: bool
    feedback: str
    raw_output: str
```

## 4. Extension points

- **New agent role** (e.g. `SecurityReviewer`): implement `BaseAgent`, add it
  to the orchestrator's pipeline.
- **New backend**: implement `LLMBackend.complete`; nothing else changes.
- **New tool**: add a function to `tools.py`, expose it to the relevant
  agent's prompt/interface.
- **Smarter stopping logic**: today it's "reviewer passed or max iterations."
  A production version could add a cost budget, a timeout, or a
  human-in-the-loop approval gate before `CODE` is allowed to touch real
  repositories.

## 5. Known limitations of this prototype

- `MockLLMBackend` only "understands" a fixed set of demo tasks; it's a stand-in
  for a real model, not a general code generator. Swap in a real
  `LLMBackend` implementation for open-ended tasks.
- No persistent memory across runs — each `run.py` invocation starts a fresh
  workspace.
- No git integration, no multi-file cross-referencing beyond what's in the
  current workspace, no network access from generated code.
- Single-threaded orchestration — one task at a time, no parallel sub-agents.

## 6. Why this is a reasonable baseline to build on

The seams that matter for a *real* coding agent are already here:
sandboxed tool access, a swappable model backend, a bounded retry loop driven
by an actual test run (not the model's self-assessment), and a clear
separation between "decide what to do," "do it," and "check it." Everything
past this point — smarter planning, parallel sub-agents, richer tools, a real
LLM backend — is additive, not a rewrite.

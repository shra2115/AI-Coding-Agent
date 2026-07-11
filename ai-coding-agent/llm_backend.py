"""
LLM backend abstraction.

Every agent talks to an `LLMBackend`, never to a specific provider SDK. This
keeps the multi-agent logic completely decoupled from *which* model answers
the prompts.

This file ships:
  - `LLMBackend`: the abstract interface.
  - `MockLLMBackend`: a deterministic, fully offline implementation with no
    API key required, so the whole pipeline is runnable immediately.
  - `RealLLMBackend`: an intentionally unimplemented stub showing exactly
    where to wire in a real model client later. Implementing it is the only
    change needed to move from "demo" to "general purpose."
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


class LLMBackend(ABC):
    """Minimal interface every agent depends on."""

    @abstractmethod
    def complete(self, *, role: str, system: str, prompt: str) -> str:
        """Return a text completion for the given role/system/prompt."""
        raise NotImplementedError


class RealLLMBackend(LLMBackend):
    """
    Stub for a real model client.

    Intentionally left unimplemented in this environment (no API keys are
    configured here). To activate it: implement `complete` to call your LLM
    provider of choice, then pass `RealLLMBackend()` into the agents instead
    of `MockLLMBackend()` in run.py / app.py. No other file needs to change.

    Example implementation using the Anthropic API:

        import os
        import anthropic

        class RealLLMBackend(LLMBackend):
            def __init__(self):
                self.client = anthropic.Anthropic(
                    api_key=os.environ["ANTHROPIC_API_KEY"]
                )

            def complete(self, *, role, system, prompt):
                resp = self.client.messages.create(
                    model="claude-sonnet-4-6",
                    max_tokens=2000,
                    system=system,
                    messages=[{"role": "user", "content": prompt}],
                )
                return resp.content[0].text
    """

    def complete(self, *, role: str, system: str, prompt: str) -> str:
        raise NotImplementedError(
            "RealLLMBackend.complete() is not implemented. Plug in a real "
            "model client here (any provider/SDK) to move beyond the demo "
            "tasks supported by MockLLMBackend."
        )


# ---------------------------------------------------------------------------
# MockLLMBackend: offline, deterministic, no API key
# ---------------------------------------------------------------------------

@dataclass
class _TaskTemplate:
    """A canned (plan, code, tests) bundle for one demo task pattern."""

    keywords: list
    plan: list
    code_first_attempt: str
    code_fixed_attempt: str
    test_code: str
    is_buggy_first: bool = False


class MockLLMBackend(LLMBackend):
    """
    Deterministic offline backend used by default.

    It recognizes a handful of demo task patterns via keyword matching and
    returns canned (but genuinely correct, genuinely runnable) plans/code/
    tests for them. One template deliberately returns a buggy first
    implementation so the Reviewer -> feedback -> Coder loop has something
    real to fix, demonstrating the iteration mechanism rather than just the
    happy path.

    This is a stand-in for a real model, not a general code generator.
    """

    def __init__(self):
        self._attempt_counts: dict = {}
        self._templates = _build_templates()

    # -- public interface -----------------------------------------------

    def complete(self, *, role: str, system: str, prompt: str) -> str:
        if role == "planner":
            return self._plan(prompt)
        if role == "coder":
            return self._code(prompt)
        if role == "reviewer":
            return self._review_note(prompt)
        return "MockLLMBackend: no handler for role '%s'." % role

    # -- role handlers -----------------------------------------------------

    def _match_template(self, text: str):
        text_lower = text.lower()
        for template in self._templates:
            if any(kw in text_lower for kw in template.keywords):
                return template
        return None

    def _plan(self, task: str) -> str:
        template = self._match_template(task)
        if template is None:
            return (
                "1. No known template for this task in MockLLMBackend.\n"
                "2. Write a minimal stub and report that a real LLM backend "
                "is required for open-ended tasks."
            )
        return "\n".join(f"{i+1}. {step}" for i, step in enumerate(template.plan))

    def _code(self, prompt: str) -> str:
        """
        `prompt` is expected to contain the original task description plus,
        on later attempts, reviewer feedback. We use the attempt count for
        this exact task text to decide whether to return the buggy or fixed
        version, for templates that have both.
        """
        template = self._match_template(prompt)
        if template is None:
            return _fallback_code()

        key = template.keywords[0]
        attempt = self._attempt_counts.get(key, 0)
        self._attempt_counts[key] = attempt + 1

        if template.is_buggy_first and attempt == 0:
            code = template.code_first_attempt
        else:
            code = template.code_fixed_attempt

        return _format_code_response(code, template.test_code)

    def _review_note(self, prompt: str) -> str:
        # The Reviewer agent actually runs pytest for the real verdict; this
        # text is just a human-readable annotation included in its report.
        return "Static check: code compiles and follows the requested interface."


def _format_code_response(code: str, test_code: str) -> str:
    return (
        "```solution.py\n" + code.strip() + "\n```\n"
        "```test_solution.py\n" + test_code.strip() + "\n```"
    )


def _fallback_code() -> str:
    code = (
        "def solution(*args, **kwargs):\n"
        "    raise NotImplementedError(\n"
        "        'MockLLMBackend has no template for this task. '\n"
        "        'Implement RealLLMBackend to handle open-ended requests.'\n"
        "    )\n"
    )
    test = (
        "import pytest\n"
        "from solution import solution\n\n"
        "def test_not_implemented():\n"
        "    with pytest.raises(NotImplementedError):\n"
        "        solution()\n"
    )
    return _format_code_response(code, test)


def _build_templates():
    templates = []

    # 1. Reverse a string -- deliberately buggy first attempt
    templates.append(_TaskTemplate(
        keywords=["reverse"],
        plan=[
            "Define a function `solution(s)` that returns the reversed string.",
            "Write a pytest test covering a normal word, an empty string, and a palindrome.",
            "Run the tests and fix any failures.",
        ],
        is_buggy_first=True,
        code_first_attempt=(
            "def solution(s):\n"
            "    # BUG: slices off the last character instead of reversing\n"
            "    return s[:-1]\n"
        ),
        code_fixed_attempt=(
            "def solution(s):\n"
            "    return s[::-1]\n"
        ),
        test_code=(
            "from solution import solution\n\n"
            "def test_normal_word():\n"
            "    assert solution('hello') == 'olleh'\n\n"
            "def test_empty_string():\n"
            "    assert solution('') == ''\n\n"
            "def test_palindrome():\n"
            "    assert solution('level') == 'level'\n"
        ),
    ))

    # 2. FizzBuzz
    fizzbuzz_code = (
        "def solution(n):\n"
        "    result = []\n"
        "    for i in range(1, n + 1):\n"
        "        if i % 15 == 0:\n"
        "            result.append('FizzBuzz')\n"
        "        elif i % 3 == 0:\n"
        "            result.append('Fizz')\n"
        "        elif i % 5 == 0:\n"
        "            result.append('Buzz')\n"
        "        else:\n"
        "            result.append(str(i))\n"
        "    return result\n"
    )
    templates.append(_TaskTemplate(
        keywords=["fizzbuzz", "fizz buzz"],
        plan=[
            "Define `solution(n)` returning a list of FizzBuzz strings for 1..n.",
            "Write tests for n=15 covering Fizz, Buzz, FizzBuzz, and plain numbers.",
            "Run the tests and confirm they pass.",
        ],
        code_first_attempt=fizzbuzz_code,
        code_fixed_attempt=fizzbuzz_code,
        test_code=(
            "from solution import solution\n\n"
            "def test_fizzbuzz_15():\n"
            "    out = solution(15)\n"
            "    assert out[0] == '1'\n"
            "    assert out[2] == 'Fizz'\n"
            "    assert out[4] == 'Buzz'\n"
            "    assert out[14] == 'FizzBuzz'\n"
        ),
    ))

    # 3. Palindrome check
    palindrome_code = (
        "def solution(s):\n"
        "    cleaned = ''.join(ch.lower() for ch in s if ch.isalnum())\n"
        "    return cleaned == cleaned[::-1]\n"
    )
    templates.append(_TaskTemplate(
        keywords=["palindrome"],
        plan=[
            "Define `solution(s)` returning True if `s` is a palindrome, ignoring case and punctuation.",
            "Write tests for a simple palindrome, a non-palindrome, and a phrase with spaces/punctuation.",
            "Run the tests and confirm they pass.",
        ],
        code_first_attempt=palindrome_code,
        code_fixed_attempt=palindrome_code,
        test_code=(
            "from solution import solution\n\n"
            "def test_simple_palindrome():\n"
            "    assert solution('level') is True\n\n"
            "def test_non_palindrome():\n"
            "    assert solution('hello') is False\n\n"
            "def test_phrase_with_punctuation():\n"
            "    assert solution('A man, a plan, a canal: Panama') is True\n"
        ),
    ))

    # 4. Factorial
    factorial_code = (
        "def solution(n):\n"
        "    if n < 0:\n"
        "        raise ValueError('n must be non-negative')\n"
        "    result = 1\n"
        "    for i in range(2, n + 1):\n"
        "        result *= i\n"
        "    return result\n"
    )
    templates.append(_TaskTemplate(
        keywords=["factorial"],
        plan=[
            "Define `solution(n)` returning n! for n >= 0, raising ValueError for negatives.",
            "Write tests for 0!, a small case, and the negative-input error.",
            "Run the tests and confirm they pass.",
        ],
        code_first_attempt=factorial_code,
        code_fixed_attempt=factorial_code,
        test_code=(
            "import pytest\n"
            "from solution import solution\n\n"
            "def test_zero():\n"
            "    assert solution(0) == 1\n\n"
            "def test_five():\n"
            "    assert solution(5) == 120\n\n"
            "def test_negative_raises():\n"
            "    with pytest.raises(ValueError):\n"
            "        solution(-1)\n"
        ),
    ))

    # 5. Prime check
    prime_code = (
        "def solution(n):\n"
        "    if n < 2:\n"
        "        return False\n"
        "    for i in range(2, int(n ** 0.5) + 1):\n"
        "        if n % i == 0:\n"
        "            return False\n"
        "    return True\n"
    )
    templates.append(_TaskTemplate(
        keywords=["prime"],
        plan=[
            "Define `solution(n)` returning True if n is prime.",
            "Write tests for a prime, a composite, and an edge case below 2.",
            "Run the tests and confirm they pass.",
        ],
        code_first_attempt=prime_code,
        code_fixed_attempt=prime_code,
        test_code=(
            "from solution import solution\n\n"
            "def test_prime():\n"
            "    assert solution(17) is True\n\n"
            "def test_composite():\n"
            "    assert solution(18) is False\n\n"
            "def test_below_two():\n"
            "    assert solution(1) is False\n"
        ),
    ))

    # 6. Sum / add two numbers
    add_code = (
        "def solution(a, b):\n"
        "    return a + b\n"
    )
    templates.append(_TaskTemplate(
        keywords=["sum of two", "add two", "addition"],
        plan=[
            "Define `solution(a, b)` returning a + b.",
            "Write tests for positive numbers, negatives, and floats.",
            "Run the tests and confirm they pass.",
        ],
        code_first_attempt=add_code,
        code_fixed_attempt=add_code,
        test_code=(
            "from solution import solution\n\n"
            "def test_positive():\n"
            "    assert solution(2, 3) == 5\n\n"
            "def test_negative():\n"
            "    assert solution(-2, -3) == -5\n\n"
            "def test_floats():\n"
            "    assert solution(1.5, 2.5) == 4.0\n"
        ),
    ))

    return templates

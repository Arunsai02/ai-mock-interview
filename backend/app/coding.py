"""Coding Interview Mode (ROADMAP Phase 1).

Question generation: real LLM structured JSON when configured (reusing
llm._call_llm_json validation/retry), curated stdin/stdout mock bank
otherwise / on any failure. Feedback: real LLM when configured,
deterministic heuristics in mock mode (labelled as such).

Execution: ONLY through Judge0. User code is never executed on this
server. If Judge0 is not configured or unreachable we raise
Judge0Unavailable and the API returns a clear 503 — never fake results.
"""

import hashlib
import json
import logging
import re
from urllib.parse import urlparse

import httpx
from pydantic import BaseModel, Field, field_validator

from . import llm
from .config import settings

logger = logging.getLogger(__name__)

LANGUAGES = ("java", "python", "javascript", "cpp")
DIFFICULTIES = ("easy", "medium", "hard")

# Judge0 CE language ids (overridable via JUDGE0_LANGUAGE_IDS JSON).
_DEFAULT_LANGUAGE_IDS = {"java": 62, "python": 71, "javascript": 63, "cpp": 54}


class CodingExample(BaseModel):
    input: str = ""
    output: str = ""
    explanation: str = ""


class CodingTestCase(BaseModel):
    stdin: str = ""
    expected_stdout: str = ""


class GeneratedCodingQuestion(BaseModel):
    title: str
    topic: str = ""
    description: str
    examples: list[CodingExample] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    starter_code: dict[str, str] = Field(default_factory=dict)
    test_cases: list[CodingTestCase] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)
    expected_time_complexity: str = ""
    expected_space_complexity: str = ""

    @field_validator("title", "description")
    @classmethod
    def _non_empty(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("must not be empty")
        return value.strip()


class CodeFeedback(BaseModel):
    correctness: float = Field(ge=0, le=10)
    quality: float = Field(ge=0, le=10)
    complexity: float = Field(ge=0, le=10)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    complexity_note: str = ""
    source: str = "heuristic"  # heuristic (mock mode) | llm


def starter_templates(title: str = "the problem") -> dict[str, str]:
    return {
        "java": (
            "import java.util.*;\n\n"
            "public class Main {\n"
            "    public static void main(String[] args) {\n"
            "        Scanner sc = new Scanner(System.in);\n"
            f"        // TODO: read input from stdin, solve {title}, print the answer.\n"
            "    }\n}\n"
        ),
        "python": (
            "import sys\n\n\n"
            "def solve() -> None:\n"
            "    data = sys.stdin.read()\n"
            f"    # TODO: parse input, solve {title}, print the answer.\n\n\n"
            'if __name__ == "__main__":\n'
            "    solve()\n"
        ),
        "javascript": (
            'const fs = require("fs");\n\n'
            'const input = fs.readFileSync(0, "utf8");\n'
            f"// TODO: parse input, solve {title}, console.log the answer.\n"
        ),
        "cpp": (
            "#include <bits/stdc++.h>\n"
            "using namespace std;\n\n"
            "int main() {\n"
            "    ios::sync_with_stdio(false);\n"
            "    cin.tie(nullptr);\n"
            f"    // TODO: read input from stdin, solve {title}, print the answer.\n"
            "    return 0;\n}\n"
        ),
    }


def _problem(title, topic, description, examples, constraints, tests, hints, time_c, space_c):
    return GeneratedCodingQuestion(
        title=title, topic=topic, description=description,
        examples=[CodingExample(**e) for e in examples],
        constraints=constraints,
        starter_code=starter_templates(title),
        test_cases=[CodingTestCase(stdin=i, expected_stdout=o) for i, o in tests],
        hints=hints, expected_time_complexity=time_c,
        expected_space_complexity=space_c,
    )


# Curated stdin/stdout bank. Every expected output below is hand-verified.
MOCK_BANK: dict[str, list[GeneratedCodingQuestion]] = {
    "easy": [
        _problem(
            "Sum of Array", "Arrays",
            "Read an integer n, then n integers. Print their sum.\nInput format: first line n, second line n space-separated integers.",
            [{"input": "5\n1 2 3 4 5", "output": "15", "explanation": "1+2+3+4+5 = 15"}],
            ["1 <= n <= 10^5", "Each value fits in a 32-bit signed integer; the sum may need 64-bit."],
            [("5\n1 2 3 4 5", "15"), ("1\n-7", "-7"), ("4\n10 -3 2 8", "17"), ("3\n0 0 0", "0")],
            ["Read all integers from stdin first; the first one is the count.",
             "Accumulate into a 64-bit variable (long/long long) to avoid overflow.",
             "Print only the sum, nothing else."],
            "O(n)", "O(1)",
        ),
        _problem(
            "Count Vowels", "Strings",
            "Read one line of text. Print how many vowels (a, e, i, o, u, either case) it contains.",
            [{"input": "Hello World", "output": "3", "explanation": "e, o, o"}],
            ["The line may contain spaces and punctuation.", "Length <= 10^5."],
            [("Hello World", "3"), ("xyz", "0"), ("AEIOU", "5"), ("Programming", "3")],
            ["Lowercase each character before checking, or check both cases.",
             "A set/string of vowels makes the check one lookup.",
             "Count, then print the count."],
            "O(n)", "O(1)",
        ),
        _problem(
            "Maximum Element", "Arrays",
            "Read an integer n, then n integers. Print the largest value.\nInput format: first line n, second line n space-separated integers.",
            [{"input": "5\n3 9 2 9 4", "output": "9", "explanation": "9 is the maximum"}],
            ["1 <= n <= 10^5", "Values may be negative."],
            [("5\n3 9 2 9 4", "9"), ("3\n-5 -2 -9", "-2"), ("1\n42", "42")],
            ["Initialise the answer with the first element, not 0 (all values may be negative).",
             "One pass is enough; no sorting needed.",
             "Update the maximum whenever you see a larger value."],
            "O(n)", "O(1)",
        ),
        _problem(
            "Reverse String", "Strings",
            "Read one line of text and print it reversed.",
            [{"input": "hello", "output": "olleh", "explanation": ""}],
            ["The line may contain spaces; keep them.", "Length <= 10^5."],
            [("hello", "olleh"), ("a b c", "c b a"), ("racecar", "racecar")],
            ["Read the whole line, including spaces.",
             "Two pointers swapping from both ends works in place.",
             "Print the reversed line exactly."],
            "O(n)", "O(n)",
        ),
    ],
    "medium": [
        _problem(
            "Two Sum Indices", "Hash Map",
            "Read n, then n integers, then a target on the last line. Print the 0-based indices i j (i < j) of two numbers that add up to the target, space-separated. Exactly one solution exists.\nInput format: line1 n, line2 n integers, line3 target.",
            [{"input": "4\n2 7 11 15\n9", "output": "0 1", "explanation": "2 + 7 = 9"}],
            ["2 <= n <= 10^5", "Exactly one valid pair."],
            [("4\n2 7 11 15\n9", "0 1"), ("3\n3 2 4\n6", "1 2"), ("2\n-1 5\n4", "0 1")],
            ["For each value x you need target - x; store seen values with their index.",
             "A hash map gives O(1) average lookup for the complement.",
             "Check the complement before inserting the current value."],
            "O(n)", "O(n)",
        ),
        _problem(
            "Valid Parentheses", "Stack",
            "Read one line containing only (), [] and {}. Print YES if the brackets are balanced and correctly nested, otherwise NO.",
            [{"input": "({[]})", "output": "YES", "explanation": ""},
             {"input": "(]", "output": "NO", "explanation": ""}],
            ["Length <= 10^5.", "The line may be empty (print YES)."],
            [("({[]})", "YES"), ("(]", "NO"), ("(((", "NO"), ("{[()]}", "YES"), (")(", "NO")],
            ["Push opening brackets onto a stack.",
             "On a closing bracket, the stack top must be its matching opener.",
             "Balanced means the stack is empty at the end."],
            "O(n)", "O(n)",
        ),
        _problem(
            "Longest Substring Without Repeating Characters", "Strings / Sliding Window",
            "Read one line of text. Print the length of the longest substring without repeating characters.",
            [{"input": "abcabcbb", "output": "3", "explanation": "abc"}],
            ["Length <= 10^5.", "Characters are printable ASCII, may include spaces."],
            [("abcabcbb", "3"), ("bbbbb", "1"), ("pwwkew", "3"), ("", "0")],
            ["Use a sliding window with two pointers.",
             "Track the last index where each character was seen.",
             "When a repeat appears inside the window, move the left edge past it."],
            "O(n)", "O(min(n, alphabet))",
        ),
        _problem(
            "Most Frequent Number", "Hash Map",
            "Read n, then n integers. Print the most frequent value; if tied, print the smallest such value.\nInput format: line1 n, line2 n integers.",
            [{"input": "6\n1 3 2 3 1 3", "output": "3", "explanation": "3 appears 3 times"}],
            ["1 <= n <= 10^5"],
            [("6\n1 3 2 3 1 3", "3"), ("4\n5 5 2 2", "2"), ("1\n9", "9")],
            ["Count frequencies in a hash map first.",
             "Then scan entries keeping the best count, breaking ties by smaller value.",
             "Careful: tie-breaking is on the value, not first-seen order."],
            "O(n)", "O(n)",
        ),
    ],
    "hard": [
        _problem(
            "Coin Change (Minimum Coins)", "Dynamic Programming",
            "Read an amount, then the number of coin denominations k, then k coin values. Print the minimum number of coins needed to make the amount, or -1 if impossible. Unlimited coins of each denomination.\nInput format: line1 amount, line2 k, line3 k integers.",
            [{"input": "11\n3\n1 2 5", "output": "3", "explanation": "5 + 5 + 1"}],
            ["0 <= amount <= 10^4", "1 <= k <= 100"],
            [("11\n3\n1 2 5", "3"), ("3\n1\n2", "-1"), ("0\n2\n1 5", "0"), ("7\n3\n2 3 4", "2")],
            ["Greedy fails here; think dynamic programming over amounts.",
             "dp[a] = min coins for amount a; dp[0] = 0, others start at infinity.",
             "For each coin c <= a: dp[a] = min(dp[a], dp[a-c] + 1)."],
            "O(amount * k)", "O(amount)",
        ),
        _problem(
            "Longest Increasing Subsequence Length", "Dynamic Programming / Binary Search",
            "Read n, then n integers. Print the length of the longest strictly increasing subsequence.\nInput format: line1 n, line2 n integers.",
            [{"input": "8\n10 9 2 5 3 7 101 18", "output": "4", "explanation": "2 3 7 101"}],
            ["1 <= n <= 10^5"],
            [("8\n10 9 2 5 3 7 101 18", "4"), ("5\n5 4 3 2 1", "1"), ("6\n1 2 2 3 4 5", "5")],
            ["O(n^2) DP works for small n but not 10^5.",
             "Maintain tails[]: smallest possible tail of an increasing subsequence of each length.",
             "Binary-search the position to replace for each value (strictly increasing: lower_bound)."],
            "O(n log n)", "O(n)",
        ),
        _problem(
            "Minimum Window Substring Length", "Strings / Sliding Window",
            "Read two lines: text s, then pattern t. Print the length of the smallest substring of s containing every character of t (with multiplicity), or 0 if none exists.",
            [{"input": "ADOBECODEBANC\nABC", "output": "4", "explanation": "BANC"}],
            ["Lengths <= 10^5.", "Letters only."],
            [("ADOBECODEBANC\nABC", "4"), ("a\na", "1"), ("a\nb", "0"), ("aa\nAA", "0")],
            ["Sliding window: expand right until the window covers t, then shrink left.",
             "Track needed counts and how many distinct characters are satisfied.",
             "Update the answer each time the window is valid while shrinking."],
            "O(|s| + |t|)", "O(alphabet)",
        ),
    ],
}

_SKILL_TOPIC_HINTS = [
    (("string", "text"), ("Strings", "Sliding")),
    (("stack",), ("Stack",)),
    (("hash", "map", "dictionary"), ("Hash Map",)),
    (("dynamic", "dp"), ("Dynamic Programming",)),
    (("array", "list"), ("Arrays", "Hash Map")),
    (("binary search", "sorting", "sort"), ("Binary Search", "Arrays")),
]


def _mock_generate(role: str, skills: list[str], difficulty: str) -> GeneratedCodingQuestion:
    pool = MOCK_BANK[difficulty]
    lowered = " ".join(skills).lower()
    preferred = [
        p for p in pool
        if any(
            any(fragment in p.topic for fragment in fragments)
            for keywords, fragments in _SKILL_TOPIC_HINTS
            if any(keyword in lowered for keyword in keywords)
        )
    ]
    candidates = preferred or pool
    seed = int(hashlib.sha256(
        f"{role}|{','.join(skills)}|{difficulty}".encode()).hexdigest(), 16)
    # Deep copy so callers can mutate starter code safely.
    return candidates[seed % len(candidates)].model_copy(deep=True)


def _real_generate(role, skills, language, difficulty) -> GeneratedCodingQuestion:
    prompt = f"""Generate one coding interview problem as JSON only.

Role: {role}
Candidate skills: {", ".join(skills) if skills else "general data structures and algorithms"}
Difficulty: {difficulty}
Primary language: {language}

The problem MUST be a stdin/stdout program: the solution reads all input
from standard input and prints only the answer to standard output.
Include 3-5 test cases with exact stdin and expected_stdout, 3 progressive
hints that do NOT reveal the full solution, and starter code for java,
python, javascript and cpp that reads stdin.

Return JSON in exactly this shape:
{{"title": "...", "topic": "...", "description": "...",
"examples": [{{"input": "...", "output": "...", "explanation": "..."}}],
"constraints": ["..."],
"starter_code": {{"java": "...", "python": "...", "javascript": "...", "cpp": "..."}},
"test_cases": [{{"stdin": "...", "expected_stdout": "..."}}],
"hints": ["...", "...", "..."],
"expected_time_complexity": "O(...)", "expected_space_complexity": "O(...)"}}"""
    question = llm._call_llm_json(prompt, GeneratedCodingQuestion)
    if len(question.test_cases) < 2 or not question.hints:
        raise ValueError("LLM coding question missing test cases or hints")
    templates = starter_templates(question.title)
    for lang in LANGUAGES:
        if not (question.starter_code.get(lang) or "").strip():
            question.starter_code[lang] = templates[lang]
    return question


def generate_coding_question(role, skills, language, difficulty):
    """Return (question, source) where source is 'llm' or 'mock'."""
    if llm.llm_mode() != "mock":
        try:
            return _real_generate(role, skills, language, difficulty), "llm"
        except Exception as exc:
            logger.warning("LLM coding question failed, using mock bank: %s", exc)
    return _mock_generate(role, skills, difficulty), "mock"


# --- Judge0 execution --------------------------------------------------------

class Judge0Unavailable(Exception):
    """Judge0 not configured / unreachable — user-safe message (HTTP 503)."""


def judge0_language_id(language: str) -> int:
    ids = dict(_DEFAULT_LANGUAGE_IDS)
    if settings.judge0_language_ids:
        try:
            overrides = json.loads(settings.judge0_language_ids)
            for key, value in overrides.items():
                if key in ids:
                    ids[key] = int(value)
        except (ValueError, TypeError):
            logger.warning("JUDGE0_LANGUAGE_IDS is not valid JSON; ignoring")
    return ids[language]


def _judge0_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if settings.judge0_api_key:
        headers["X-RapidAPI-Key"] = settings.judge0_api_key
        host = settings.judge0_api_host or urlparse(settings.judge0_base_url).netloc
        if host:
            headers["X-RapidAPI-Host"] = host
    if settings.judge0_auth_token:
        headers["X-Auth-Token"] = settings.judge0_auth_token
    return headers


def execute_code(language: str, code: str, stdin: str) -> dict:
    """Run code on Judge0 (wait=true). Never executes locally.

    Returns normalised {stdout, stderr, compile_output, status,
    time_seconds, memory_kb}. Raises Judge0Unavailable on config /
    network / HTTP failure so the API can say so honestly.
    """
    if not settings.judge0_base_url:
        raise Judge0Unavailable(
            "Code execution is not configured: set JUDGE0_BASE_URL (and "
            "JUDGE0_API_KEY for RapidAPI) in backend/.env, then restart "
            "the backend. See README 'Coding Interview Mode'."
        )
    try:
        response = httpx.post(
            f"{settings.judge0_base_url}/submissions",
            params={"base64_encoded": "false", "wait": "true"},
            headers=_judge0_headers(),
            json={
                "source_code": code,
                "language_id": judge0_language_id(language),
                "stdin": stdin,
            },
            timeout=settings.judge0_timeout_seconds,
        )
        response.raise_for_status()
        data = response.json()
    except Judge0Unavailable:
        raise
    except Exception as exc:
        logger.warning("Judge0 execution failed: %s", exc)
        raise Judge0Unavailable(
            "Code execution service (Judge0) is unreachable or rejected "
            "the request. Check JUDGE0_BASE_URL / JUDGE0_API_KEY in "
            "backend/.env, or try again shortly. No result was faked."
        ) from exc
    status = data.get("status") or {}
    time_value = data.get("time")
    return {
        "stdout": data.get("stdout") or "",
        "stderr": data.get("stderr") or "",
        "compile_output": data.get("compile_output") or "",
        "status": status.get("description") or "Unknown",
        "time_seconds": float(time_value) if time_value not in (None, "") else None,
        "memory_kb": data.get("memory"),
    }


def outputs_match(actual: str, expected: str) -> bool:
    """Whitespace-tolerant stdout comparison (trailing spaces/newlines)."""
    def norm(text: str) -> list[str]:
        return [line.rstrip() for line in (text or "").strip().splitlines()]
    return norm(actual) == norm(expected)


# --- Feedback ----------------------------------------------------------------

def _heuristic_feedback(question, language, code, results, hints_used) -> CodeFeedback:
    total = len(results) or 1
    passed = sum(1 for r in results if r.get("passed"))
    ratio = passed / total
    lines = [line for line in code.splitlines() if line.strip()]
    lowered = code.lower()
    nested_loops = len(re.findall(r"\b(for|while)\b", lowered)) >= 2 and (
        "for" in lowered and lowered.count("for") >= 2
        and re.search(r"(for|while)[\s\S]{0,200}?\n\s{4,}(for|while)\b", lowered)
        is not None
    )
    uses_hash = any(tok in lowered for tok in ("hashmap", "hashset", "dict", "set(", "unordered_map", "new map", "new set"))
    has_comments = any(tok in code for tok in ("//", "#", "/*"))
    compile_failed = any(r.get("compile_output") for r in results)

    correctness = round(1 + ratio * 9, 1) if not compile_failed else 1.0
    quality = 5.0
    quality += 1.5 if len(lines) >= 8 else 0
    quality += 1.0 if has_comments else 0
    quality += 1.0 if re.search(r"\b(def|function|void|int|public|private)\b", lowered) else 0
    quality -= 1.5 if len(lines) > 120 else 0
    quality = round(max(1.0, min(10.0, quality)), 1)
    complexity = 8.0 if uses_hash else 6.5
    if nested_loops:
        complexity = 4.5
    if ratio == 1 and not nested_loops:
        complexity = max(complexity, 8.0)

    strengths, gaps = [], []
    if passed == total and total:
        strengths.append(f"Passed all {total} test cases.")
    elif passed:
        strengths.append(f"Passed {passed} of {total} test cases.")
    if uses_hash:
        strengths.append("Uses a hash-based structure for fast lookups.")
    if has_comments:
        strengths.append("Code includes comments explaining intent.")
    if compile_failed:
        gaps.append("Code did not compile/run — check the compile output first.")
    elif ratio < 1:
        gaps.append("Some test cases fail — compare your output with the expected output and check edge cases (empty, single element, negatives).")
    if nested_loops:
        gaps.append("Nested loops suggest quadratic time; look for a hash map / two-pointer / sliding-window approach.")
    if hints_used:
        gaps.append(f"You used {hints_used} hint(s) — try a similar problem without hints next.")
    if not gaps:
        gaps.append("Try explaining your approach and complexity out loud, like in a real interview.")
    if not strengths:
        strengths.append("Attempted the problem — now focus on getting one test case passing.")

    return CodeFeedback(
        correctness=correctness, quality=quality, complexity=complexity,
        strengths=strengths, gaps=gaps,
        complexity_note=(
            f"Expected around {question.expected_time_complexity or 'an efficient'} time"
            + (f" and {question.expected_space_complexity} space." if question.expected_space_complexity else ".")
            + (" Nested loops were detected, which usually means O(n^2)." if nested_loops else "")
        ),
        source="heuristic",
    )


def generate_feedback(question, language, code, results, hints_used) -> CodeFeedback:
    if llm.llm_mode() != "mock":
        try:
            passed = sum(1 for r in results if r.get("passed"))
            prompt = f"""Review this coding interview submission as JSON only.

Problem: {question.title}
Description: {question.description}
Expected complexity: time {question.expected_time_complexity}, space {question.expected_space_complexity}
Language: {language}
Test results: {passed}/{len(results)} passed. Statuses: {", ".join(r.get("status", "") for r in results)}
Hints used: {hints_used}
Candidate code:
{code[:8000]}

Score 0-10: correctness (test outcomes + logic), quality (readability,
structure, naming), complexity (time/space vs expected). Do not reveal a
full solution.

Return JSON exactly:
{{"correctness": 0, "quality": 0, "complexity": 0, "strengths": ["..."],
"gaps": ["..."], "complexity_note": "...", "source": "llm"}}"""
            feedback = llm._call_llm_json(prompt, CodeFeedback)
            feedback.source = "llm"
            return feedback
        except Exception as exc:
            logger.warning("LLM code feedback failed, using heuristic: %s", exc)
    return _heuristic_feedback(question, language, code, results, hints_used)

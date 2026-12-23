"""Additional Features data (ROADMAP Phase 10): company prep collections
and the deterministic daily challenge. Collections reuse the RAG bank."""

import hashlib
from datetime import date

COMPANIES = [
    {
        "slug": "infosys", "name": "Infosys",
        "focus": ["Java", "Data Structures", "SQL", "OOP", "HR"],
        "coding_difficulty": "easy",
        "tips": [
            "Off-campus drives test aptitude + coding (arrays/strings) first.",
            "Know Java OOP, collections and basic SQL joins cold.",
            "HR round: project explanation, relocation, bond/agreement clarity.",
        ],
    },
    {
        "slug": "tcs", "name": "TCS",
        "focus": ["Java", "SQL", "Data Structures", "HR"],
        "coding_difficulty": "easy",
        "tips": [
            "NQT-style: verbal, reasoning, programming logic and 1-2 coding questions.",
            "Prepare core Java/Python basics and your final-year project deeply.",
        ],
    },
    {
        "slug": "amazon", "name": "Amazon",
        "focus": ["Data Structures", "System Design Basics", "Behavioral", "Java"],
        "coding_difficulty": "medium",
        "tips": [
            "Leadership Principles drive behavioral rounds — prepare STAR stories.",
            "Coding: hash maps, trees, graphs, sliding window; always state complexity.",
        ],
    },
    {
        "slug": "google", "name": "Google",
        "focus": ["Data Structures", "Algorithms", "System Design Basics"],
        "coding_difficulty": "hard",
        "tips": [
            "Think out loud; brute force first, then optimise with complexity analysis.",
            "Edge cases and testing your own code matter as much as the solution.",
        ],
    },
    {
        "slug": "microsoft", "name": "Microsoft",
        "focus": ["Data Structures", "OOP", "System Design Basics", "Behavioral"],
        "coding_difficulty": "medium",
        "tips": [
            "Design questions value trade-off discussion over one right answer.",
            "Know OOP design and clean, testable code.",
        ],
    },
    {
        "slug": "flipkart", "name": "Flipkart",
        "focus": ["Data Structures", "Java", "REST API", "SQL"],
        "coding_difficulty": "medium",
        "tips": [
            "Machine-coding rounds: build a small working system in 90 minutes.",
            "Backend roles probe APIs, DB design and concurrency basics.",
        ],
    },
    {
        "slug": "startups", "name": "Product Startups",
        "focus": ["React", "JavaScript", "REST API", "Projects", "SQL"],
        "coding_difficulty": "easy",
        "tips": [
            "Your projects are the interview — know every tech choice and trade-off.",
            "Expect take-home tasks and live debugging of your own code.",
        ],
    },
]


def company_by_slug(slug: str) -> dict | None:
    return next((c for c in COMPANIES if c["slug"] == slug), None)


def daily_challenge(today: date | None = None) -> dict:
    """Deterministic challenge for the date (same for everyone that day)."""
    today = today or date.today()
    seed = int(hashlib.sha256(today.isoformat().encode()).hexdigest(), 16)
    kinds = [
        ("coding", "Solve one coding problem and pass all test cases",
         "Open Coding, pick your language, and submit a solution that passes every test."),
        ("interview", "Complete a 5-question mock interview",
         "Start a mock interview on your weakest topic and finish all questions."),
        ("voice", "Record one voice answer and check speech analysis",
         "Answer by voice; aim for 120-150 WPM and under 3 filler words."),
        ("question-bank", "Master 3 question-bank questions",
         "Search the question bank for a weak topic, answer 3 questions out loud, then check outlines."),
        ("roadmap", "Finish today's roadmap task",
         "Open your learning roadmap and complete the next daily task."),
    ]
    kind, title, description = kinds[seed % len(kinds)]
    return {
        "date": today.isoformat(),
        "key": f"{today.isoformat()}-{kind}",
        "kind": kind,
        "title": title,
        "description": description,
    }

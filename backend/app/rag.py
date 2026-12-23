"""RAG-Based Interview Question Bank (ROADMAP Phase 6).

Central bank of questions with answers/explanations/topics, embedded at
768 dims (pgvector on PostgreSQL, JSON on SQLite — models.EmbeddingVector)
via the existing llm.embed_text() service (real provider or local
fallback). Semantic retrieval ranks by cosine similarity; near-duplicates
are rejected on insert and de-duplicated in results. Grounded generation
retrieves relevant bank questions first, then asks the LLM to generate
new questions grounded in them (mock mode returns the retrieved set,
rephrased by topic, so it works with no API key).
"""

import logging

from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from . import coding, llm, matching
from .models import BankQuestion

logger = logging.getLogger(__name__)

DUPLICATE_THRESHOLD = 0.92
RESULT_DEDUPE_THRESHOLD = 0.90

_EXTRA_SEED = [
    ("Behavioral", "Teamwork",
     "Tell me about a time you disagreed with a teammate on a technical decision. How did you resolve it?",
     "STAR: situation, your view with evidence, listening, compromise/experiment, outcome, lesson.",
     ["disagreement", "evidence", "compromise", "outcome"]),
    ("Behavioral", "Ownership",
     "Describe a time you took ownership of a problem that was not officially yours.",
     "STAR: spotted issue, why it mattered, actions you took, measurable result.",
     ["ownership", "initiative", "result"]),
    ("HR", "Career Goals",
     "Where do you see yourself in 3 years, and how does this role help you get there?",
     "Growth in depth (system design, ownership), realistic milestones, link to the company's work.",
     ["growth", "goals", "role", "learn"]),
    ("HR", "Strengths",
     "What is your biggest strength and weakness as a developer?",
     "Strength with project evidence; real weakness + concrete steps you take to manage it.",
     ["strength", "weakness", "example", "improve"]),
    ("Technical", "System Design Basics",
     "How would you design a URL shortener for a small team?",
     "Requirements, API, hash/base62 code generation, DB schema, redirect flow, caching, scaling bottlenecks.",
     ["hash", "database", "cache", "redirect", "scale"]),
    ("Technical", "Git",
     "Explain git merge vs rebase, and when you would use each.",
     "Merge preserves history with a merge commit; rebase rewrites for linear history; never rebase shared branches.",
     ["merge", "rebase", "history", "branch"]),
    ("Technical", "Testing",
     "How do you decide what to unit test, and what makes a good unit test?",
     "Test behaviour not implementation, arrange-act-assert, fast/isolated/deterministic, edge cases, mock boundaries.",
     ["unit test", "mock", "edge case", "assert"]),
    ("Technical", "OOP",
     "Explain encapsulation, inheritance, polymorphism and abstraction with one example each.",
     "Definitions plus concrete class examples; favour composition over deep inheritance.",
     ["encapsulation", "inheritance", "polymorphism", "abstraction"]),
]


def _embedding_text(category, topic, question_text, skill_tags) -> str:
    return f"{category} {topic} {' '.join(skill_tags)} {question_text}"


def seed_question_bank(db: Session) -> int:
    """Insert seed questions if the bank is empty. Returns count added."""
    if db.query(BankQuestion).filter(BankQuestion.source == "seed").first():
        return 0
    added = 0

    def add(category, topic, text, outline, keywords, difficulty="medium"):
        nonlocal added
        skill_tags = matching.extract_skills(f"{topic} {text}")
        question = BankQuestion(
            category=category, topic=topic, question_text=text,
            answer_outline=outline, explanation=outline,
            difficulty=difficulty, source="seed",
            embedding=llm.embed_text(
                _embedding_text(category, topic, text, skill_tags)
            ),
        )
        question.expected_keywords = keywords
        question.skill_tags = skill_tags
        db.add(question)
        added += 1

    # Existing interview question bank (Technical + HR).
    for topic_key, items in llm.QUESTION_BANK.items():
        category = "HR" if topic_key == "hr" else "Technical"
        topic = topic_key.title() if topic_key != "hr" else "HR"
        for text, keywords, outline in items:
            add(category, topic, text, outline, keywords)
    # Coding problems from the Phase 1 mock bank.
    for difficulty, problems in coding.MOCK_BANK.items():
        for problem in problems:
            add(
                "Coding", problem.topic,
                f"{problem.title}: {problem.description}",
                f"Expected {problem.expected_time_complexity} time, "
                f"{problem.expected_space_complexity} space. "
                + " ".join(problem.hints),
                [], difficulty,
            )
    for category, topic, text, outline, keywords in _EXTRA_SEED:
        add(category, topic, text, outline, keywords)
    db.commit()
    logger.info("Seeded question bank with %d questions", added)
    return added


def _visible(db: Session, user_id: int):
    return db.query(BankQuestion).filter(
        or_(BankQuestion.created_by.is_(None), BankQuestion.created_by == user_id)
    )


def search_questions(
    db: Session, user_id: int, query: str, category: str | None = None,
    limit: int = 10,
) -> list[tuple[BankQuestion, float]]:
    """Semantic search: cosine similarity over embeddings, deduped."""
    seed_question_bank(db)
    rows = _visible(db, user_id)
    if category:
        rows = rows.filter(BankQuestion.category == category)
    questions = rows.all()
    query_embedding = llm.embed_text(query)
    scored = []
    for question in questions:
        if not question.embedding:
            question.embedding = llm.embed_text(_embedding_text(
                question.category, question.topic,
                question.question_text, question.skill_tags,
            ))
        similarity = matching.cosine_similarity(query_embedding, question.embedding)
        scored.append((question, round(similarity, 4)))
    scored.sort(key=lambda item: -item[1])
    # Drop near-duplicates from the result set.
    results: list[tuple[BankQuestion, float]] = []
    for question, similarity in scored:
        if any(
            matching.cosine_similarity(question.embedding, kept.embedding)
            >= RESULT_DEDUPE_THRESHOLD
            for kept, _ in results
        ):
            continue
        results.append((question, similarity))
        if len(results) >= limit:
            break
    db.commit()
    return results


def find_duplicate(db: Session, user_id: int, question_text: str):
    """Return (existing, similarity) if a near-duplicate already exists."""
    embedding = llm.embed_text(question_text)
    best, best_similarity = None, 0.0
    for question in _visible(db, user_id).all():
        if not question.embedding:
            continue
        similarity = matching.cosine_similarity(embedding, question.embedding)
        if similarity > best_similarity:
            best, best_similarity = question, similarity
    if best is not None and best_similarity >= DUPLICATE_THRESHOLD:
        return best, round(best_similarity, 4), embedding
    return None, round(best_similarity, 4), embedding


class _GroundedQuestions(BaseModel):
    questions: list[dict] = Field(default_factory=list)


def grounded_generate(db, user_id, role, skills, category, difficulty, count):
    """Retrieve relevant bank questions, then generate grounded new ones.

    Returns (questions, retrieved, source). Mock mode: retrieved bank
    questions are returned as the practice set (honest, no fake AI).
    """
    query = f"{role} {' '.join(skills)} {category or ''} {difficulty}"
    retrieved = search_questions(db, user_id, query, category, limit=max(count * 2, 6))
    retrieved_questions = [q for q, _ in retrieved]

    if llm.llm_mode() != "mock":
        try:
            context = "\n".join(
                f"- [{q.category}/{q.topic}] {q.question_text} "
                f"(outline: {q.answer_outline[:200]})"
                for q in retrieved_questions
            )
            prompt = f"""Generate {count} new mock interview questions as JSON only,
grounded in the retrieved question bank below. Do not copy them verbatim;
vary angle/depth for a {role} candidate with skills: {", ".join(skills) or "general"}.
Difficulty: {difficulty}. Category: {category or "mixed"}.

Retrieved bank questions:
{context}

Return JSON exactly:
{{"questions": [{{"question_text": "...", "topic": "...",
"category": "Technical|HR|Behavioral|Coding",
"expected_keywords": ["..."], "ideal_answer_outline": "..."}}]}}"""
            payload = llm._call_llm_json(prompt, _GroundedQuestions)
            questions = [
                q for q in payload.questions
                if isinstance(q, dict) and q.get("question_text")
            ][:count]
            if questions:
                return questions, retrieved, "llm-grounded"
        except Exception as exc:
            logger.warning("Grounded generation failed, using retrieved set: %s", exc)

    questions = [
        {
            "question_text": q.question_text, "topic": q.topic,
            "category": q.category,
            "expected_keywords": q.expected_keywords,
            "ideal_answer_outline": q.answer_outline,
        }
        for q in retrieved_questions[:count]
    ]
    return questions, retrieved, "retrieved"

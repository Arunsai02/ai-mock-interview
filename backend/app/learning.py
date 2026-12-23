"""Personalized Learning Roadmap (ROADMAP Phase 2).

Analyses interview answers (weak topics, per-topic averages) and coding
attempts (failed topics) to rank skills to improve, then builds a 7-day
or 30-day plan of daily tasks. Real LLM when configured (structured
JSON, validated), deterministic template plan otherwise / on failure.
"""

import logging
from collections import Counter, defaultdict

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from . import llm
from .models import CodingSession, InterviewSession

logger = logging.getLogger(__name__)

DEFAULT_TOPICS = ["Data Structures", "Java", "SQL", "REST API", "HR"]


class RoadmapTaskDraft(BaseModel):
    day_number: int = Field(ge=1, le=30)
    title: str
    description: str = ""
    topic: str = ""
    practice: str = ""


class RoadmapDraft(BaseModel):
    summary: str = ""
    tasks: list[RoadmapTaskDraft] = Field(default_factory=list)


def analyze_weak_topics(db: Session, user_id: int) -> tuple[list[dict], int]:
    """Rank topics needing work. Returns ([{topic, average_score, signals}], sessions)."""
    sessions = (
        db.query(InterviewSession)
        .filter(InterviewSession.user_id == user_id)
        .all()
    )
    topic_scores: dict[str, list[float]] = defaultdict(list)
    weak_counter: Counter[str] = Counter()
    for session in sessions:
        for question in session.questions:
            if question.answer:
                topic_scores[question.topic].append(question.answer.average_score)
                weak_counter.update(question.answer.weak_topics)

    coding_sessions = (
        db.query(CodingSession).filter(CodingSession.user_id == user_id).all()
    )
    for coding_session in coding_sessions:
        topic = coding_session.question.topic if coding_session.question else ""
        if not topic:
            continue
        failed = any(
            a.kind == "submit" and a.total_count and (a.passed_count or 0) < a.total_count
            for a in coding_session.attempts
        )
        if failed:
            weak_counter[topic] += 2
            topic_scores[topic].append(4.0)

    ranked = []
    for topic in set(topic_scores) | set(weak_counter):
        scores = topic_scores.get(topic, [])
        average = round(sum(scores) / len(scores), 2) if scores else None
        # Priority: low average + repeated weak signals.
        priority = (10 - (average if average is not None else 5)) + weak_counter[topic] * 1.5
        ranked.append({
            "topic": topic, "average_score": average,
            "signals": weak_counter[topic], "priority": round(priority, 2),
        })
    ranked.sort(key=lambda item: -item["priority"])
    # Only surface topics that actually look weak, unless nothing else.
    weak = [r for r in ranked if (r["average_score"] or 10) < 7 or r["signals"] > 0]
    return (weak or ranked), len(sessions) + len(coding_sessions)


_TASK_TEMPLATES = [
    ("Revise core concepts: {topic}",
     "Go through the fundamentals of {topic} and write one-page notes in your own words: definition, how it works, trade-offs.",
     "Answer 3 mock questions on {topic} out loud, 2 minutes each."),
    ("Deep dive: {topic} internals",
     "Study how {topic} works under the hood and the common interview traps. Note 5 likely follow-up questions and answers.",
     "Do a 5-question mock interview focused only on {topic}."),
    ("Hands-on practice: {topic}",
     "Build a tiny example using {topic} from scratch without looking at old code, then explain each part.",
     "Solve one coding problem related to {topic} (Coding section) and review the feedback."),
    ("Common mistakes: {topic}",
     "List the mistakes you made on {topic} in past answers and write the corrected version of each answer.",
     "Re-answer your weakest {topic} question and compare scores."),
    ("Explain it simply: {topic}",
     "Teach {topic} as if to a junior: simple analogy first, then technical depth, then a project example.",
     "Record a voice answer on {topic} and check clarity and structure."),
]


def _template_plan(weak_topics: list[dict], duration_days: int) -> RoadmapDraft:
    topics = [item["topic"] for item in weak_topics] or DEFAULT_TOPICS
    tasks: list[RoadmapTaskDraft] = []
    for day in range(1, duration_days + 1):
        if day == duration_days:
            tasks.append(RoadmapTaskDraft(
                day_number=day, title="Full mock interview + review",
                description="Take a complete mock interview mixing your weakest topics, then review every gap and update your notes.",
                topic=", ".join(topics[:3]),
                practice="Create a new interview with topics: " + ", ".join(topics[:3]),
            ))
            continue
        if day % 7 == 0:
            tasks.append(RoadmapTaskDraft(
                day_number=day, title="Weekly revision + coding practice",
                description="Revise this week's notes, redo one coding problem you failed, and note what improved.",
                topic=topics[(day // 7 - 1) % len(topics)],
                practice="One coding session at your current difficulty; aim to pass all tests.",
            ))
            continue
        topic = topics[(day - 1) % len(topics)]
        title, description, practice = _TASK_TEMPLATES[(day - 1) % len(_TASK_TEMPLATES)]
        tasks.append(RoadmapTaskDraft(
            day_number=day, title=title.format(topic=topic),
            description=description.format(topic=topic), topic=topic,
            practice=practice.format(topic=topic),
        ))
    focus = ", ".join(topics[:3])
    return RoadmapDraft(
        summary=f"{duration_days}-day plan focused on: {focus}. "
                "Generated from your interview scores and weak topics.",
        tasks=tasks,
    )


def generate_roadmap(weak_topics: list[dict], duration_days: int):
    """Return (RoadmapDraft, source)."""
    if llm.llm_mode() != "mock":
        try:
            prompt = f"""Create a {duration_days}-day interview learning plan as JSON only.

Weak topics (ranked, with average scores /10):
{weak_topics if weak_topics else "no interview data yet; use core SDE topics"}

Exactly one task per day (day_number 1..{duration_days}). Each task:
title, description (what to study, concrete), topic, practice (one
practice activity). Prioritise the weakest topics early, include weekly
revision and a final full mock interview.

Return JSON exactly:
{{"summary": "...", "tasks": [{{"day_number": 1, "title": "...",
"description": "...", "topic": "...", "practice": "..."}}]}}"""
            draft = llm._call_llm_json(prompt, RoadmapDraft)
            days = {task.day_number for task in draft.tasks}
            if len(draft.tasks) < duration_days or max(days) > duration_days:
                raise ValueError("LLM roadmap does not cover the plan duration")
            return draft, "llm"
        except Exception as exc:
            logger.warning("LLM roadmap failed, using template plan: %s", exc)
    return _template_plan(weak_topics, duration_days), "heuristic"

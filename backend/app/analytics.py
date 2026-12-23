"""Interview Analytics and Reporting (ROADMAP Phase 9).

Aggregates interview sessions, coding attempts and speech analyses:
latest-vs-previous, improvement over time, skill-wise performance,
repeated weak topics, 30/90-day views, coding + communication summary,
and a downloadable PDF report (PyMuPDF).
"""

import textwrap
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import pymupdf as fitz
from sqlalchemy.orm import Session

from .models import CodingSession, InterviewSession, SpeechAnalysis


def _aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def build_analytics(db: Session, user_id: int, days: int = 0) -> dict:
    cutoff = (
        datetime.now(timezone.utc) - timedelta(days=days) if days > 0 else None
    )

    def in_window(value) -> bool:
        if cutoff is None:
            return True
        moment = _aware(value)
        return moment is not None and moment >= cutoff

    sessions = [
        s for s in db.query(InterviewSession)
        .filter(InterviewSession.user_id == user_id)
        .order_by(InterviewSession.created_at.asc(), InterviewSession.id.asc())
        .all()
        if in_window(s.created_at)
    ]
    completed = [s for s in sessions if s.status == "completed" and s.overall_score is not None]

    latest = completed[-1] if completed else None
    previous = completed[-2] if len(completed) >= 2 else None
    comparison = None
    if latest:
        comparison = {
            "latest": {
                "session_id": latest.id, "role": latest.role,
                "overall_score": latest.overall_score,
                "created_at": _aware(latest.created_at).isoformat(),
            },
            "previous": (
                {
                    "session_id": previous.id, "role": previous.role,
                    "overall_score": previous.overall_score,
                    "created_at": _aware(previous.created_at).isoformat(),
                }
                if previous else None
            ),
            "score_delta": (
                round(latest.overall_score - previous.overall_score, 2)
                if previous else None
            ),
        }

    score_series = [
        {
            "session_id": s.id, "role": s.role,
            "overall_score": s.overall_score,
            "date": _aware(s.created_at).date().isoformat(),
        }
        for s in completed
    ]
    improvement = None
    if len(completed) >= 2:
        improvement = round(
            completed[-1].overall_score - completed[0].overall_score, 2
        )

    topic_scores: dict[str, list[float]] = defaultdict(list)
    weak_counter: Counter[str] = Counter()
    dimension_totals = {"correctness": [], "depth": [], "clarity": [], "examples": []}
    for session in sessions:
        for question in session.questions:
            if question.answer:
                topic_scores[question.topic].append(question.answer.average_score)
                weak_counter.update(question.answer.weak_topics)
                for dimension in dimension_totals:
                    dimension_totals[dimension].append(
                        getattr(question.answer, dimension)
                    )
    skill_performance = [
        {
            "topic": topic,
            "average_score": round(sum(scores) / len(scores), 2),
            "answers": len(scores),
        }
        for topic, scores in sorted(
            topic_scores.items(), key=lambda item: sum(item[1]) / len(item[1])
        )
    ]
    repeated_weak = [
        {"topic": topic, "count": count}
        for topic, count in weak_counter.most_common(10) if count >= 1
    ]
    dimension_averages = {
        dimension: (round(sum(values) / len(values), 2) if values else None)
        for dimension, values in dimension_totals.items()
    }

    coding_sessions = [
        s for s in db.query(CodingSession)
        .filter(CodingSession.user_id == user_id).all()
        if in_window(s.created_at)
    ]
    submissions = [
        attempt
        for session in coding_sessions
        for attempt in session.attempts if attempt.kind == "submit"
    ]
    coding_by_topic: dict[str, list[float]] = defaultdict(list)
    for session in coding_sessions:
        topic = session.question.topic if session.question else "Coding"
        for attempt in session.attempts:
            if attempt.kind == "submit" and attempt.total_count:
                coding_by_topic[topic].append(
                    (attempt.passed_count or 0) / attempt.total_count * 10
                )
    coding_summary = {
        "sessions": len(coding_sessions),
        "completed_sessions": sum(
            1 for s in coding_sessions if s.status == "completed"
        ),
        "submissions": len(submissions),
        "average_pass_rate_percent": (
            round(
                sum((a.passed_count or 0) / a.total_count for a in submissions)
                / len(submissions) * 100, 1,
            )
            if submissions else None
        ),
        "by_topic": [
            {"topic": topic, "average_score": round(sum(v) / len(v), 2),
             "submissions": len(v)}
            for topic, v in sorted(coding_by_topic.items())
        ],
        "hints_used": sum(s.hints_revealed for s in coding_sessions),
    }

    speech_rows = [
        row for row in db.query(SpeechAnalysis)
        .filter(SpeechAnalysis.user_id == user_id).all()
        if in_window(row.created_at)
    ]
    clarities = [r.metrics.get("clarity_score") for r in speech_rows]
    clarities = [c for c in clarities if isinstance(c, (int, float))]
    wpms = [r.metrics.get("words_per_minute") for r in speech_rows]
    wpms = [w for w in wpms if isinstance(w, (int, float))]
    fillers = [r.metrics.get("filler_rate_percent") for r in speech_rows]
    fillers = [f for f in fillers if isinstance(f, (int, float))]
    communication = {
        "analyses": len(speech_rows),
        "average_clarity": round(sum(clarities) / len(clarities), 2) if clarities else None,
        "average_wpm": round(sum(wpms) / len(wpms), 1) if wpms else None,
        "average_filler_rate_percent": (
            round(sum(fillers) / len(fillers), 1) if fillers else None
        ),
    }

    return {
        "window_days": days,
        "total_sessions": len(sessions),
        "completed_sessions": len(completed),
        "average_score": (
            round(sum(s.overall_score for s in completed) / len(completed), 2)
            if completed else None
        ),
        "best_score": max((s.overall_score for s in completed), default=None),
        "improvement_first_to_latest": improvement,
        "latest_vs_previous": comparison,
        "score_series": score_series,
        "skill_performance": skill_performance,
        "repeated_weak_topics": repeated_weak,
        "dimension_averages": dimension_averages,
        "coding": coding_summary,
        "communication": communication,
    }


def build_pdf_report(data: dict, user_name: str = "") -> bytes:
    lines: list[tuple[str, int, bool]] = [
        ("Interview Analytics Report", 18, True),
        (f"{user_name}  Window: {'all time' if not data['window_days'] else str(data['window_days']) + ' days'}", 11, False),
        ("", 11, False),
        (f"Sessions: {data['completed_sessions']} completed / {data['total_sessions']} total", 12, False),
        (f"Average score: {data['average_score']}  Best: {data['best_score']}  "
         f"Improvement (first to latest): {data['improvement_first_to_latest']}", 12, False),
        ("", 11, False),
    ]
    comparison = data.get("latest_vs_previous")
    if comparison:
        lines.append(("Latest vs previous", 13, True))
        lines.append((f"Latest: {comparison['latest']['role']} — {comparison['latest']['overall_score']}/10", 11, False))
        if comparison["previous"]:
            lines.append((f"Previous: {comparison['previous']['role']} — {comparison['previous']['overall_score']}/10 "
                          f"(delta {comparison['score_delta']})", 11, False))
        lines.append(("", 11, False))
    if data["skill_performance"]:
        lines.append(("Skill-wise performance (weakest first)", 13, True))
        for item in data["skill_performance"]:
            lines.append((f"- {item['topic']}: {item['average_score']}/10 over {item['answers']} answer(s)", 11, False))
        lines.append(("", 11, False))
    if data["repeated_weak_topics"]:
        lines.append(("Repeated weak topics", 13, True))
        for item in data["repeated_weak_topics"]:
            lines.append((f"- {item['topic']} (x{item['count']})", 11, False))
        lines.append(("", 11, False))
    lines.append(("Score dimensions", 13, True))
    for dimension, value in data["dimension_averages"].items():
        lines.append((f"- {dimension}: {value}", 11, False))
    lines.append(("", 11, False))
    coding = data["coding"]
    lines += [
        ("Coding performance", 13, True),
        (f"Sessions {coding['sessions']} ({coding['completed_sessions']} completed), "
         f"submissions {coding['submissions']}, average pass rate "
         f"{coding['average_pass_rate_percent']}%, hints used {coding['hints_used']}", 11, False),
    ]
    for item in coding["by_topic"]:
        lines.append((f"- {item['topic']}: {item['average_score']}/10", 11, False))
    lines.append(("", 11, False))
    comm = data["communication"]
    lines += [
        ("Communication (speech analysis)", 13, True),
        (f"Analyses {comm['analyses']}, average clarity {comm['average_clarity']}/10, "
         f"average pace {comm['average_wpm']} WPM, filler rate "
         f"{comm['average_filler_rate_percent']}%", 11, False),
    ]

    document = fitz.open()
    page = document.new_page()
    y = 56
    for text, size, bold in lines:
        for chunk in textwrap.wrap(text, width=95) or [""]:
            if y > 790:
                page = document.new_page()
                y = 56
            page.insert_text((48, y), chunk, fontsize=size,
                             fontname="hebo" if bold else "helv")
            y += size + 6
    return document.tobytes()

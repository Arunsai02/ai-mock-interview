"""ATS Resume Analyzer (ROADMAP Phase 3).

Heuristic analysis always works offline (section detection, skill
dictionary from matching.py, weak-verb/vague-bullet checks, JD keyword
coverage + embedding similarity). When a real LLM is configured it adds
improved bullet suggestions (structured JSON, validated); heuristic
rewrites are the fallback and are labelled by `source`.
PDF report is generated with PyMuPDF (already a dependency).
"""

import logging
import re
import textwrap

import pymupdf as fitz
from pydantic import BaseModel, Field

from . import llm, matching

logger = logging.getLogger(__name__)

SECTION_PATTERNS = {
    "summary": r"\b(summary|profile|objective|about)\b",
    "skills": r"\b(skills|technologies|tech stack|technical skills)\b",
    "experience": r"\b(experience|employment|work history|internship)\b",
    "projects": r"\b(projects|portfolio)\b",
    "education": r"\b(education|degree|university|college|b\.?tech|bachelor)\b",
    "certifications": r"\b(certifications?|certificates?|courses?)\b",
    "achievements": r"\b(achievements?|awards?|honou?rs?)\b",
}
REQUIRED_SECTIONS = ["skills", "experience", "projects", "education"]

WEAK_VERBS = [
    "worked on", "helped", "responsible for", "involved in", "participated",
    "did", "made", "handled", "assisted", "supported", "was part of",
]
STRONG_VERB_SUGGESTIONS = {
    "worked on": "Built / Developed",
    "helped": "Contributed to / Delivered",
    "responsible for": "Owned / Led",
    "involved in": "Implemented",
    "participated": "Collaborated on",
    "did": "Completed / Executed",
    "made": "Created / Built",
    "handled": "Managed / Resolved",
    "assisted": "Supported delivery of",
    "supported": "Enabled",
    "was part of": "Contributed to",
}
VAGUE_PHRASES = [
    "various", "etc", "many", "several", "things", "stuff", "good knowledge",
    "familiar with", "basic knowledge", "hardworking", "team player",
    "quick learner", "as soon as possible",
]


class _ImprovedBullets(BaseModel):
    improved_bullets: list[dict] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)


def _lines(text: str) -> list[str]:
    return [line.strip(" •-*·\t") for line in text.splitlines() if line.strip()]


def _section_lines(text: str, section: str) -> list[str]:
    """Lines under a section heading until the next known heading."""
    pattern = SECTION_PATTERNS[section]
    other_patterns = [p for name, p in SECTION_PATTERNS.items() if name != section]
    collecting, collected = False, []
    for raw in text.splitlines():
        line = raw.strip()
        lowered = line.lower()
        is_heading = len(line) <= 60 and re.search(pattern, lowered)
        if is_heading and not collecting:
            collecting = True
            continue
        if collecting:
            if len(line) <= 60 and any(re.search(p, lowered) for p in other_patterns):
                break
            if line:
                collected.append(line.strip(" •-*·"))
    return collected[:12]


def extract_resume(text: str) -> dict:
    lowered = text.lower()
    sections_present = [
        name for name, pattern in SECTION_PATTERNS.items()
        if re.search(pattern, lowered)
    ]
    bullets = [
        line for line in _lines(text)
        if len(line.split()) >= 4 and not line.endswith(":")
    ]
    weak_bullets, vague_bullets = [], []
    for bullet in bullets:
        bullet_lower = bullet.lower()
        for verb in WEAK_VERBS:
            if verb in bullet_lower:
                weak_bullets.append({
                    "bullet": bullet, "weak_phrase": verb,
                    "suggestion": STRONG_VERB_SUGGESTIONS.get(verb, "Use a strong action verb"),
                })
                break
        vague_hits = [phrase for phrase in VAGUE_PHRASES if phrase in bullet_lower]
        has_number = bool(re.search(r"\d", bullet))
        if vague_hits or (len(bullet.split()) > 6 and not has_number and bullet_lower.split()[0] in ("developed", "built", "created", "implemented", "designed")):
            vague_bullets.append({
                "bullet": bullet,
                "reason": (
                    f"Vague wording: {', '.join(vague_hits)}" if vague_hits
                    else "No measurable result (add numbers: users, %, time saved)"
                ),
            })
    return {
        "skills": matching.extract_skills(text),
        "education": _section_lines(text, "education"),
        "experience": _section_lines(text, "experience"),
        "projects": _section_lines(text, "projects"),
        "sections_present": sections_present,
        "missing_sections": [s for s in REQUIRED_SECTIONS if s not in sections_present],
        "weak_bullets": weak_bullets[:10],
        "vague_bullets": vague_bullets[:10],
        "contact": {
            "email": bool(re.search(r"[^@\s]+@[^@\s]+\.[^@\s]+", text)),
            "phone": bool(re.search(r"(\+?\d[\d\s-]{8,}\d)", text)),
            "links": re.findall(r"https?://[^\s)]+", text)[:5],
        },
        "word_count": len(text.split()),
        "bullet_count": len(bullets),
        "quantified_bullets": sum(1 for b in bullets if re.search(r"\d", b)),
    }


def _jd_keywords(jd_text: str) -> list[str]:
    """Important JD terms: known skills + frequent capitalised/tech words."""
    skills = matching.extract_skills(jd_text)
    words = re.findall(r"[A-Za-z][A-Za-z+#.]{2,}", jd_text)
    stop = {"the", "and", "with", "for", "you", "will", "our", "are", "have",
            "experience", "work", "team", "role", "skills", "years", "using",
            "development", "software", "engineer", "required", "knowledge"}
    counts: dict[str, int] = {}
    for word in words:
        key = word.lower()
        if key not in stop:
            counts[key] = counts.get(key, 0) + 1
    frequent = [w for w, c in sorted(counts.items(), key=lambda kv: -kv[1]) if c >= 2][:20]
    return skills, frequent


def analyze_resume(resume_text: str, job_descriptions: list[dict]) -> dict:
    extracted = extract_resume(resume_text)
    resume_embedding = llm.embed_text(resume_text)

    jd_results = []
    for jd in job_descriptions:
        jd_text = jd.get("text", "")
        matched, missing = matching.compare_skills(resume_text, jd_text)
        jd_skills, frequent = _jd_keywords(jd_text)
        resume_lower = resume_text.lower()
        keyword_hits = [w for w in frequent if w in resume_lower]
        keyword_coverage = (
            round(len(keyword_hits) / len(frequent) * 100, 1) if frequent else 100.0
        )
        similarity = matching.match_score_percent(
            resume_embedding, llm.embed_text(jd_text)
        ) or 0.0
        skill_coverage = (
            len(matched) / len(jd_skills) * 100 if jd_skills else 100.0
        )
        score = round(skill_coverage * 0.5 + keyword_coverage * 0.25 + similarity * 0.25, 1)
        jd_results.append({
            "title": jd.get("title") or "Job description",
            "score": score,
            "matched_skills": matched,
            "missing_skills": missing,
            "keyword_coverage": keyword_coverage,
            "missing_keywords": [w for w in frequent if w not in resume_lower][:15],
            "similarity": round(similarity, 1),
        })

    # Base ATS score: sections, contact, skills, quantified bullets, length.
    score = 0.0
    score += len([s for s in REQUIRED_SECTIONS if s in extracted["sections_present"]]) / len(REQUIRED_SECTIONS) * 30
    score += 10 if extracted["contact"]["email"] else 0
    score += 5 if extracted["contact"]["phone"] else 0
    score += 5 if extracted["contact"]["links"] else 0
    score += min(len(extracted["skills"]), 12) / 12 * 20
    if extracted["bullet_count"]:
        score += extracted["quantified_bullets"] / extracted["bullet_count"] * 15
    score += 15 if 250 <= extracted["word_count"] <= 900 else 7
    score -= min(len(extracted["weak_bullets"]), 5) * 1.0
    ats_score = round(max(0.0, min(100.0, score)), 1)
    if jd_results:
        ats_score = round(ats_score * 0.5 + max(r["score"] for r in jd_results) * 0.5, 1)

    suggestions: list[str] = []
    if extracted["missing_sections"]:
        suggestions.append(f"Add missing section(s): {', '.join(extracted['missing_sections'])}.")
    if not extracted["contact"]["email"]:
        suggestions.append("Add a professional email address.")
    if not extracted["contact"]["links"]:
        suggestions.append("Add GitHub/LinkedIn/portfolio links.")
    if extracted["weak_bullets"]:
        suggestions.append("Replace weak verbs (worked on, helped, responsible for) with strong action verbs (built, led, shipped).")
    if extracted["quantified_bullets"] < max(2, extracted["bullet_count"] // 3):
        suggestions.append("Quantify more bullets with numbers: users, performance %, time saved, scale.")
    for result in jd_results:
        if result["missing_skills"]:
            suggestions.append(
                f"For '{result['title']}', missing skills: {', '.join(result['missing_skills'][:8])} — add them only if you genuinely have them."
            )
    if extracted["word_count"] < 250:
        suggestions.append("Resume looks short; expand projects/experience bullets.")
    if extracted["word_count"] > 900:
        suggestions.append("Resume looks long for a fresher; aim for one tight page.")

    improved, source = _improved_bullets(resume_text, extracted, jd_results)
    return {
        "extracted": extracted, "ats_score": ats_score,
        "jd_results": jd_results, "suggestions": suggestions,
        "improved_bullets": improved, "source": source,
    }


def _improved_bullets(resume_text, extracted, jd_results):
    weak = extracted["weak_bullets"][:5]
    if llm.llm_mode() != "mock" and weak:
        try:
            prompt = f"""Improve these resume bullets as JSON only. Keep them truthful:
do not invent numbers or skills; use [X] placeholders where a metric
would help. Bullets: {[item['bullet'] for item in weak]}
Missing JD skills: {[r['missing_skills'] for r in jd_results]}

Return JSON exactly:
{{"improved_bullets": [{{"original": "...", "improved": "..."}}],
"suggestions": ["..."]}}"""
            result = llm._call_llm_json(prompt, _ImprovedBullets)
            if result.improved_bullets:
                return result.improved_bullets, "llm"
        except Exception as exc:
            logger.warning("LLM bullet improvement failed, using heuristic: %s", exc)
    improved = []
    for item in weak:
        bullet = item["bullet"]
        replacement = item["suggestion"].split(" / ")[0]
        improved_text = re.sub(
            re.escape(item["weak_phrase"]), replacement, bullet, count=1, flags=re.I
        )
        if not re.search(r"\d", improved_text):
            improved_text = improved_text.rstrip(".") + ", improving [metric] by [X]%."
        improved.append({"original": bullet, "improved": improved_text})
    return improved, "heuristic"


def build_pdf_report(analysis) -> bytes:
    """Real downloadable PDF via PyMuPDF text layout."""
    extracted = analysis.extracted
    lines: list[tuple[str, int, bool]] = [
        ("ATS Resume Analysis Report", 18, True),
        (f"ATS-style score: {analysis.ats_score}/100  (source: {analysis.source})", 12, True),
        ("", 11, False),
        ("Skills found", 13, True),
        (", ".join(extracted.get("skills", [])) or "None detected", 11, False),
        ("", 11, False),
        ("Sections present: " + (", ".join(extracted.get("sections_present", [])) or "none"), 11, False),
        ("Missing sections: " + (", ".join(extracted.get("missing_sections", [])) or "none"), 11, False),
        ("", 11, False),
    ]
    for result in analysis.jd_results:
        lines += [
            (f"Job match: {result['title']} — {result['score']}/100", 13, True),
            ("Matched skills: " + (", ".join(result["matched_skills"]) or "none"), 11, False),
            ("Missing skills: " + (", ".join(result["missing_skills"]) or "none"), 11, False),
            ("Missing keywords: " + (", ".join(result.get("missing_keywords", [])) or "none"), 11, False),
            ("", 11, False),
        ]
    if extracted.get("weak_bullets"):
        lines.append(("Weak-verb bullets", 13, True))
        for item in extracted["weak_bullets"]:
            lines.append((f"- {item['bullet']}  (try: {item['suggestion']})", 11, False))
        lines.append(("", 11, False))
    if analysis.improved_bullets:
        lines.append(("Improved bullet suggestions", 13, True))
        for item in analysis.improved_bullets:
            lines.append((f"Before: {item.get('original', '')}", 11, False))
            lines.append((f"After:  {item.get('improved', '')}", 11, False))
        lines.append(("", 11, False))
    if analysis.suggestions:
        lines.append(("Suggestions", 13, True))
        for suggestion in analysis.suggestions:
            lines.append((f"- {suggestion}", 11, False))

    document = fitz.open()
    page = document.new_page()
    y = 56
    for text, size, bold in lines:
        wrapped = textwrap.wrap(text, width=95) or [""]
        for chunk in wrapped:
            if y > 790:
                page = document.new_page()
                y = 56
            page.insert_text(
                (48, y), chunk, fontsize=size,
                fontname="hebo" if bold else "helv",
            )
            y += size + 6
    return document.tobytes()

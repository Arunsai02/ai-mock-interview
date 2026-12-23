"""Resume <-> job-description matching helpers (TODO step 6).

Two independent signals are combined on the report page:

* Semantic similarity: cosine similarity between the resume embedding and
  the job-description embedding (real provider embeddings when an API key
  is configured, deterministic local fallback otherwise — see
  ``llm.embed_text``).
* Skill gap: a curated dictionary of common SDE skills is searched in both
  texts (case-insensitive, alias-aware: "JS" counts as JavaScript,
  "Postgres" as PostgreSQL, ...). Skills the JD asks for that also appear
  in the resume are "matched"; JD skills missing from the resume are the
  gap the interview questions then bias toward.
"""

import math
import re

# Canonical skill -> aliases (all matched case-insensitively). Keep the
# canonical name first in spirit: it is what the UI chips display.
SKILL_ALIASES: dict[str, list[str]] = {
    # Languages
    "Python": ["python"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp"],
    "C": ["c language", "c programming"],
    "Go": ["golang"],
    "Rust": ["rust"],
    "PHP": ["php"],
    "Ruby": ["ruby"],
    "Kotlin": ["kotlin"],
    "Swift": ["swift"],
    "SQL": ["sql"],
    "HTML": ["html", "html5"],
    "CSS": ["css", "css3"],
    # Frontend
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Angular": ["angular", "angularjs"],
    "Vue.js": ["vue", "vue.js", "vuejs"],
    "Redux": ["redux"],
    "Tailwind CSS": ["tailwind", "tailwind css"],
    "Bootstrap": ["bootstrap"],
    "Sass": ["sass", "scss"],
    "React Native": ["react native"],
    "Flutter": ["flutter"],
    # Backend
    "Node.js": ["node.js", "nodejs", "node"],
    "Express": ["express", "express.js", "expressjs"],
    "Spring Boot": ["spring boot", "springboot"],
    "Spring": ["spring framework", "spring mvc"],
    "Django": ["django"],
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "Laravel": ["laravel"],
    ".NET": [".net", "dotnet", "asp.net"],
    "GraphQL": ["graphql"],
    "REST APIs": ["rest api", "rest apis", "restful", "rest"],
    "Microservices": ["microservices", "microservice"],
    "Kafka": ["kafka"],
    "RabbitMQ": ["rabbitmq"],
    # Databases
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "SQLite": ["sqlite"],
    "Oracle": ["oracle db", "oracle database"],
    "SQL Server": ["sql server", "mssql"],
    "DynamoDB": ["dynamodb"],
    "Cassandra": ["cassandra"],
    "Elasticsearch": ["elasticsearch", "elastic search"],
    "Firebase": ["firebase", "firestore"],
    "Supabase": ["supabase"],
    "Prisma": ["prisma"],
    "SQLAlchemy": ["sqlalchemy"],
    "Hibernate": ["hibernate"],
    "JPA": ["jpa"],
    "JDBC": ["jdbc"],
    # Cloud / DevOps / tools
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "Jenkins": ["jenkins"],
    "CI/CD": ["ci/cd", "continuous integration", "continuous deployment"],
    "Git": ["git"],
    "GitHub": ["github"],
    "Linux": ["linux"],
    "Maven": ["maven"],
    "Gradle": ["gradle"],
    "Postman": ["postman"],
    "Jira": ["jira"],
    # Testing
    "Jest": ["jest"],
    "Pytest": ["pytest"],
    "JUnit": ["junit"],
    "Selenium": ["selenium"],
    "Cypress": ["cypress"],
    # Data / ML
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "Scikit-learn": ["scikit-learn", "sklearn"],
    "Power BI": ["power bi"],
    "Tableau": ["tableau"],
    "Excel": ["excel"],
    # CS fundamentals / process
    "Data Structures": ["data structures", "dsa"],
    "Algorithms": ["algorithms"],
    "OOP": ["oop", "object-oriented", "object oriented"],
    "DBMS": ["dbms", "database management"],
    "Operating Systems": ["operating systems", "operating system"],
    "Computer Networks": ["computer networks", "networking"],
    "System Design": ["system design"],
    "Agile": ["agile"],
    "Scrum": ["scrum"],
}


def _alias_pattern(alias: str) -> re.Pattern[str]:
    """Word-boundary-ish pattern for one alias.

    Plain ``\\b`` fails for aliases like ``c++``, ``c#`` or ``.net``, so we
    use lookarounds: the alias must not be glued to other word characters
    (this also stops "java" matching inside "javascript" and "go" style
    false positives for short aliases like "js"/"ts"/"ml").
    """
    return re.compile(
        r"(?<![a-z0-9+#.])" + re.escape(alias) + r"(?![a-z0-9+#])",
        re.IGNORECASE,
    )


_COMPILED: list[tuple[str, list[re.Pattern[str]]]] = [
    (skill, [_alias_pattern(alias) for alias in aliases])
    for skill, aliases in SKILL_ALIASES.items()
]


def extract_skills(text: str | None) -> list[str]:
    """Canonical skills mentioned in ``text``, in first-mention order."""
    if not text:
        return []
    found: list[tuple[int, str]] = []
    for skill, patterns in _COMPILED:
        earliest: int | None = None
        for pattern in patterns:
            match = pattern.search(text)
            if match and (earliest is None or match.start() < earliest):
                earliest = match.start()
        if earliest is not None:
            found.append((earliest, skill))
    found.sort(key=lambda item: item[0])
    # Dedupe while preserving order (canonical names are unique keys, but
    # keep this guard so the contract is explicit).
    seen: set[str] = set()
    skills: list[str] = []
    for _, skill in found:
        if skill not in seen:
            seen.add(skill)
            skills.append(skill)
    return skills


def compare_skills(
    resume_text: str | None, job_description: str | None
) -> tuple[list[str], list[str]]:
    """Return (matched_skills, missing_skills) for a resume vs a JD.

    Matched = skills the JD asks for that the resume also mentions.
    Missing = JD skills with no mention in the resume. Both follow the
    order skills first appear in the job description.
    """
    jd_skills = extract_skills(job_description)
    resume_skills = set(extract_skills(resume_text))
    matched = [skill for skill in jd_skills if skill in resume_skills]
    missing = [skill for skill in jd_skills if skill not in resume_skills]
    return matched, missing


def cosine_similarity(a: list[float] | None, b: list[float] | None) -> float:
    """Cosine similarity in [-1, 1]; 0.0 for empty/zero/mismatched vectors.

    Vectors of different lengths are compared over their shared prefix —
    this only happens if the embedding model/dimension changed between
    storing the resume embedding and creating a session, and degrading
    gracefully beats crashing the demo.
    """
    if not a or not b:
        return 0.0
    length = min(len(a), len(b))
    if length == 0:
        return 0.0
    dot = sum(float(a[i]) * float(b[i]) for i in range(length))
    norm_a = math.sqrt(sum(float(a[i]) ** 2 for i in range(length)))
    norm_b = math.sqrt(sum(float(b[i]) ** 2 for i in range(length)))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def match_score_percent(
    resume_embedding: list[float] | None, jd_embedding: list[float] | None
) -> float | None:
    """Cosine similarity as a 0-100 score (1 decimal), or None if unknown."""
    if not resume_embedding or not jd_embedding:
        return None
    similarity = cosine_similarity(resume_embedding, jd_embedding)
    return round(max(0.0, similarity) * 100, 1)

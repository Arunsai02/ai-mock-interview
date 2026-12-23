"""ROADMAP Phase 3 tests: ATS Resume Analyzer."""

import io
import uuid

import pymupdf

RESUME = """Arun Sai
arun@example.com +91 9876543210 https://github.com/Arunsai02
Summary
Software developer fresher.
Skills
Java, JavaScript, React, Node.js, MySQL, REST API, Git
Experience
Software Intern at Nirmaan Organization
- Worked on admin panel modules for registration and donations
- Built dashboard used by 50+ staff members, reducing manual work by 30%
Projects
BookLoop - React and Node.js book exchange platform with JWT auth
- Helped with various features etc
Education
BTech Computer Science, Presidency University 2024
"""

JD_JAVA = "Java Developer role. Required: Java, Spring Boot, MySQL, REST API, Docker. Java Spring Boot experience needed."
JD_JS = "Frontend Developer. Required: JavaScript, React, TypeScript, CSS. React JavaScript projects."


def _register(client):
    email = f"ats-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/auth/register",
        json={"name": "ATS User", "email": email, "password": "Password123"},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_analyze_pasted_resume_multiple_jds(client):
    headers = _register(client)
    response = client.post(
        "/ats/analyze", headers=headers,
        json={
            "resume_text": RESUME,
            "job_descriptions": [
                {"title": "Java role", "text": JD_JAVA},
                {"title": "Frontend role", "text": JD_JS},
            ],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert 0 < body["ats_score"] <= 100
    assert "Java" in body["extracted"]["skills"]
    assert body["extracted"]["missing_sections"] == []
    assert body["extracted"]["weak_bullets"], "weak verbs should be detected"
    assert len(body["jd_results"]) == 2
    java_result = body["jd_results"][0]
    assert "Java" in java_result["matched_skills"]
    assert java_result["missing_skills"], "Spring Boot/Docker should be missing"
    assert body["improved_bullets"]
    assert body["suggestions"]


def test_analyze_requires_resume_and_isolation(client):
    owner, other = _register(client), _register(client)
    assert client.post("/ats/analyze", headers=owner, json={}).status_code == 400
    assert client.post(
        "/ats/analyze", headers=owner, json={"use_saved_resume": True}
    ).status_code == 400
    analysis = client.post(
        "/ats/analyze", headers=owner, json={"resume_text": RESUME}
    ).json()
    assert client.get(f"/ats/{analysis['id']}", headers=other).status_code == 404
    assert client.get("/ats").status_code == 401


def test_pdf_report_download(client):
    headers = _register(client)
    analysis = client.post(
        "/ats/analyze", headers=headers,
        json={"resume_text": RESUME,
              "job_descriptions": [{"title": "Java role", "text": JD_JAVA}]},
    ).json()
    response = client.get(f"/ats/{analysis['id']}/report.pdf", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    with pymupdf.open(stream=response.content, filetype="pdf") as doc:
        text = "".join(page.get_text() for page in doc)
    assert "ATS Resume Analysis Report" in text
    assert "Java role" in text


def test_analyze_upload_pdf(client):
    headers = _register(client)
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((48, 48), RESUME, fontsize=9)
    pdf_bytes = document.tobytes()
    response = client.post(
        "/ats/analyze-upload", headers=headers,
        files={"file": ("resume.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"job_descriptions": '[{"title": "Java role", "text": "' + JD_JAVA + '"}]'},
    )
    assert response.status_code == 201, response.text
    assert response.json()["resume_source"] == "upload"
    # Upload also saved the resume for reuse.
    saved = client.post(
        "/ats/analyze", headers=headers, json={"use_saved_resume": True}
    )
    assert saved.status_code == 201
    assert saved.json()["resume_source"] == "saved"

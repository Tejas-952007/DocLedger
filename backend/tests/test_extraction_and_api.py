"""Quality tests for all 10 test documents (5 PDFs + 5 camera images) and Admin DB workflow."""

from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.main import app

TEST_DOCS_DIR = Path(__file__).resolve().parent.parent.parent / "test_documents"
client = TestClient(app)


@pytest.mark.parametrize(
    "filename,form_type,expected_fields",
    [
        (
            "01_admission_digital.pdf",
            "admission",
            {
                "full_name": "Aarav Rajesh Kulkarni",
                "email": "aarav.kulkarni@example.com",
                "tenth_percentage": "92.4%",
                "course": "B.Tech Computer Science",
            },
        ),
        (
            "02_admission_table.pdf",
            "admission",
            {
                "full_name": "Priya Suresh Deshmukh",
                "email": "priya.deshmukh@example.edu",
                "phone": "9765432109",
                "category": "OBC",
            },
        ),
        (
            "03_resume_digital.pdf",
            "resume",
            {
                "full_name": "Rohan Vikram Patil",
                "email": "rohan.patil.dev@example.com",
                "skills": "Python",
            },
        ),
        (
            "04_resume_modern.pdf",
            "resume",
            {
                "full_name": "Sneha Anil Joshi",
                "email": "sneha.joshi.data@example.com",
                "skills": "Pandas",
            },
        ),
        (
            "05_admission_scanned.pdf",
            "admission",
            {
                "full_name": "Omkar Mahesh Shinde",
                "email": "omkar.shinde06@example.com",
                "phone": "9850012345",
            },
        ),
        (
            "06_admission_camera_tilt.jpg",
            "admission",
            {
                "full_name": "Ananya Prakash Sawant",
                "email": "ananya.sawant@example.com",
                "course": "Electronics",
            },
        ),
        (
            "07_admission_camera_shadow.jpg",
            "admission",
            {
                "full_name": "Siddharth Nitin Kale",
                "email": "siddharth.kale@example.com",
                "phone": "9922334455",
            },
        ),
        (
            "08_resume_camera_desk.jpg",
            "resume",
            {
                "full_name": "Neha Santosh Gokhale",
                "email": "neha.gokhale@example.com",
                "skills": "Java",
            },
        ),
        (
            "09_resume_camera_lowlight.jpg",
            "resume",
            {
                "full_name": "Vivek Ramesh Bhosale",
                "email": "vivek.bhosale@example.com",
                "skills": "Django",
            },
        ),
        (
            "10_admission_camera_crumpled.jpg",
            "admission",
            {
                "full_name": "Tanvi Deepak Pawar",
                "email": "tanvi.pawar07@example.com",
                "category": "EWS",
            },
        ),
    ],
)
def test_extract_10_documents(filename: str, form_type: str, expected_fields: dict):
    doc_path = TEST_DOCS_DIR / filename
    assert doc_path.is_file(), f"Missing test document: {doc_path}"

    with doc_path.open("rb") as f:
        resp = client.post(
            "/api/extract",
            data={"form_type": form_type},
            files={"file": (filename, f)},
        )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    form_data = body["form_data"]

    for field, expected_substr in expected_fields.items():
        actual = str(form_data.get(field, ""))
        assert expected_substr.lower() in actual.lower(), (
            f"[{filename}] Field '{field}' mismatch: expected '{expected_substr}' in '{actual}'. "
            f"Raw text:\n{body['raw_text']}"
        )


def test_submission_file_storage_and_admin_review_flow():
    doc_path = TEST_DOCS_DIR / "01_admission_digital.pdf"
    raw_bytes = doc_path.read_bytes()

    # 1. Extract
    ext_resp = client.post(
        "/api/extract",
        data={"form_type": "admission"},
        files={"file": ("01_admission_digital.pdf", raw_bytes, "application/pdf")},
    )
    assert ext_resp.status_code == 200
    ext = ext_resp.json()

    # 2. User edits phone & submits
    verified_data = dict(ext["form_data"])
    verified_data["phone"] = "+91 9823011223"

    sub_resp = client.post(
        "/api/submissions",
        json={
            "form_type": "admission",
            "form_data": verified_data,
            "extracted_data": ext["form_data"],
            "confidence": ext["confidence"],
            "raw_text": ext["raw_text"],
            "stored_filename": ext["stored_filename"],
            "original_filename": ext["original_filename"],
            "mime_type": ext["mime_type"],
            "file_hash": ext["file_hash"],
        },
    )
    assert sub_resp.status_code == 201
    sub = sub_resp.json()
    sub_id = sub["id"]
    assert sub["status"] == "PENDING"

    # 3. Verify stored PDF bytes match original upload
    file_resp = client.get(f"/api/submissions/{sub_id}/file")
    assert file_resp.status_code == 200
    assert file_resp.content == raw_bytes

    # 4. Verify duplicate detection on re-upload
    dup_resp = client.post(
        "/api/extract",
        data={"form_type": "admission"},
        files={"file": ("01_admission_digital.pdf", raw_bytes, "application/pdf")},
    )
    assert dup_resp.status_code == 200
    assert dup_resp.json()["duplicate_submission_id"] is not None

    # 5. Admin edits a field
    edited_data = dict(verified_data)
    edited_data["course"] = "B.Tech Computer Science & Engineering"
    patch_resp = client.patch(
        f"/api/submissions/{sub_id}",
        json={"form_data": edited_data, "comment": "Standardized course name"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["form_data"]["course"] == "B.Tech Computer Science & Engineering"

    # 6. Admin approves
    rev_resp = client.post(
        f"/api/submissions/{sub_id}/review",
        json={"decision": "APPROVED", "comment": "All documents verified"},
    )
    assert rev_resp.status_code == 200
    reviewed = rev_resp.json()
    assert reviewed["status"] == "APPROVED"
    assert reviewed["admin_comment"] == "All documents verified"
    actions = [log["action"] for log in reviewed["audit_logs"]]
    assert "APPROVED" in actions and "EDITED" in actions and "SUBMITTED" in actions

    # 7. Verify CSV export endpoint
    csv_resp = client.get("/api/submissions/export.csv?status=APPROVED")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Aarav Rajesh Kulkarni" in csv_resp.text


def test_hard_ats_resume_auto_detect_and_all_fields():
    """Strict ('kadak') test: pipe-separated social handles, orphan bullets, and non-standard headers."""
    hard_md = """AARAV VERMA
AI & Data Science Student
Pune, Maharashtra, India  |  aarav.verma@example.com
Portfolio: aarav-verma.github.io/Portfolio  |  GitHub: aarav-verma  |  LinkedIn: aarav-verma-dev
PROFESSIONAL SUMMARY
B.Tech student in AI & Data Science building RAG and FastAPI systems.
TECHNICAL SKILLS
Programming: Python, C++, SQL, TypeScript
Frameworks & Tools: FastAPI, PostgreSQL, Docker, Next.js
FEATURED AI/ML PROJECTS
VaultAI - Sovereign AI Workbench | RAG, Docker, FastAPI
●
Built local-first document intelligence workbench.
ADDITIONAL PROJECTS
●
Movie Recommender System - Python, TF-IDF
EDUCATION
B.Tech, AI & Data Science - NMIET, Pune (Expected 2028)
CERTIFICATIONS & ACHIEVEMENTS
●
Data Analysis with Python - L&T EduTech
●
Smart India Hackathon (SIH) 2026 - Participant
WORK EXPERIENCE
Customer Success & Sales Associate - Surbhi Communication, Pune
May 2024 - Sep 2024
"""
    resp = client.post(
        "/api/extract",
        data={"form_type": "auto"},
        files={"file": ("hard_ats_resume.md", hard_md.encode("utf-8"), "text/markdown")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["form_type"] == "resume"
    fd = body["form_data"]

    assert fd["full_name"] == "AARAV VERMA"
    assert fd["email"] == "aarav.verma@example.com"
    assert "Pune" in fd["location"]
    assert "github.com/aarav-verma" in fd["github"]
    assert "linkedin.com/in/aarav-verma-dev" in fd["linkedin"]
    assert "RAG" in fd["summary"]
    assert "FastAPI" in fd["skills"] and "PostgreSQL" in fd["skills"]
    assert "VaultAI" in fd["projects"] and "Movie Recommender" in fd["projects"]
    assert "NMIET" in fd["education"]
    assert "L&T EduTech" in fd["certifications"] and "SIH" in fd["certifications"]
    assert "Surbhi Communication" in fd["experience"]


def test_two_column_numbered_sidebar_resume():
    """Strict test for 2-column OCR resumes with '01..05' sidebar numbers and slash contact bar."""
    sidebar_ocr = """Amara Okafor
AO SENIOR WEB DEVELOPER
+2348035550142/amara.okafor@example.com/12 Adetokunbo Ademola Street, Victoria Island, Lagos
01
PROFILE products for travel, fintech and e-commerce.
02 Senior Web Developer Jan 2021 - Present
EXPERIENCE Kora Travel - Lagos
Led a team of four developers.
03 B.Sc. Computer Science Oct 2010 - Jul 2014
EDUCATION University of Lagos
04 JavaScript & React PHP & MySQL
SKILLS
05 AWS Certified Developer - Associate (2023)
CERTIFICATIONS Google UX Design Certificate (2021)
"""
    resp = client.post(
        "/api/extract",
        data={"form_type": "auto"},
        files={"file": ("sidebar_resume.txt", sidebar_ocr.encode("utf-8"), "text/plain")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["form_type"] == "resume"
    fd = body["form_data"]

    assert fd["full_name"] == "Amara Okafor"
    assert fd["email"] == "amara.okafor@example.com"
    assert fd["phone"] == "+2348035550142"
    assert "Lagos" in fd["location"]
    assert "travel" in fd["summary"]
    assert "Senior Web Developer" in fd["experience"]
    assert "B.Sc." in fd["education"]
    assert "JavaScript" in fd["skills"] and "AWS" not in fd["skills"]
    assert "AWS Certified" in fd["certifications"] and "Google UX" in fd["certifications"]


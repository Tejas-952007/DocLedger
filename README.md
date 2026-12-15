<div align="center">
  <img src="frontend/src/app/icon.svg" alt="DocLedger Logo" width="56" height="56" />
  <h1>DocLedger</h1>
  <p><strong>Zero-Cost, Offline-First Document Auto-Fill, Split-Screen Verification &amp; Admin Review Platform</strong></p>

  <p>
    <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/Next.js_14-0F172A?style=flat-square&logo=nextdotjs&logoColor=white" alt="Next.js" />
    <img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
    <img src="https://img.shields.io/badge/RapidOCR-ONNX-0D6E5C?style=flat-square" alt="RapidOCR" />
    <img src="https://img.shields.io/badge/OpenCV-5C3EE8?style=flat-square&logo=opencv&logoColor=white" alt="OpenCV" />
    <img src="https://img.shields.io/badge/Cost-%240%20Offline-16A34A?style=flat-square" alt="Zero Cost" />
  </p>
</div>

---

## Overview

**DocLedger** converts unstructured documents — **digital PDFs, scanned PDFs, Word (`.docx`), Markdown (`.md`), and camera photos of paper (`.jpg`, `.png`)** — into verified, database-backed form records without any paid LLM API keys.

It supports both **Student Admission** and **Resume / CV** workflows with automatic document-type detection, confidence-scored field extraction, split-screen user verification, folder batch queuing, and an audited Admin Review Queue.

---

## Architecture & Workflow

<p align="center">
  <img src="docs/architecture-workflow.png" alt="DocLedger Architecture and Workflow" width="100%" />
</p>

```text
Upload (.pdf / .docx / .md / .jpg / .png) or Entire Folder
   │
   ▼
Unified Reader (PyMuPDF + Hyperlinks | python-docx Tables | OpenCV + RapidOCR)
   │
   ▼
Zero-Cost Pattern Parser (Auto-Detect Admission vs. Resume, Regex, Fuzzy Labels, 2-Col Sidebar OCR)
   │
   ├──► Split-Screen Verification (Inline Document / OCR Text + Confidence Badges + Edit Reset)
   │
   └──► Folder One-by-One Batch Queue ──► SQLite / PostgreSQL + Persistent File Storage
                                                  │
                                                  ▼
                                      Admin Review Queue (/admin)
                           (Inspect Original File · Save Edits · Approve / Reject · Audit Trail · Export CSV)
```

---

## Key Features

- **100% Zero-Cost Offline Extraction:**
  - **Digital PDFs:** `PyMuPDF` extracts structured text and embedded clickable hyperlinks (LinkedIn, GitHub).
  - **Scanned PDFs & Paper Camera Photos:** `OpenCV` preprocessing (EXIF auto-rotation, shadow/lighting normalization, CLAHE contrast) paired with `RapidOCR` (ONNX).
  - **Word & Markdown:** `python-docx` extracts both paragraphs and table rows; `.md`/`.txt` parses Markdown headings and key-value lines.
- **Auto-Detect & Smart Pattern Parsing:**
  - Automatically classifies documents as **Student Admission** or **Resume / CV**.
  - Handles pipe-separated (`|`) and slash-separated (`/`) contact bars, 2-column numbered sidebar layouts (`01..05`), non-standard section headers, and per-field confidence scoring (`Verified`, `Check`, `Missing`).
  - Optional local `OLLAMA_MODEL` fallback hook if you choose to run a local model.
- **Split-Screen Verification UI:**
  - Inline document preview (`Content-Disposition: inline`) beside grouped 2-column form sections, live skill chips, `All` / `Needs check` filter, and field-level `Reset`.
- **Folder One-by-One Batch Processing:**
  - Select an entire folder (`Upload Folder`) to process files sequentially into the Admin Review Queue with live progress tracking.
- **Admin Review Queue & Audit Trail:**
  - Filter by status (`All`, `Pending`, `Approved`, `Rejected`) and form type (`Admission`, `Resume`), inspect stored original files, `Save edits`, `Approve`, `Approve & Next`, `Reject` with notes, view field-level diffs in `AuditLog`, and **Export CSV**.

---

## Screenshots

<p align="center">
  <img src="website_phots/Screenshot%20from%202026-12-16%2004-09-34.png" alt="DocLedger Upload and Split-Screen Verification" width="49%" />
  <img src="website_phots/Screenshot%20from%202026-12-16%2004-09-45.png" alt="DocLedger Extracted Fields Check" width="49%" />
</p>
<p align="center">
  <img src="website_phots/Screenshot%20from%202026-12-16%2004-11-16.png" alt="DocLedger Folder Batch Queue" width="49%" />
  <img src="website_phots/Screenshot%20from%202026-12-16%2004-11-45.png" alt="DocLedger Admin Review Queue" width="49%" />
</p>
<p align="center">
  <img src="website_phots/Screenshot%20from%202026-12-16%2004-12-44.png" alt="DocLedger Admin Side-by-Side Inspector & Audit Trail" width="75%" />
</p>

---

## Project Structure

```text
DocLedger/
├── backend/
│   ├── app/
│   │   ├── extractor/
│   │   │   ├── ocr.py          # OpenCV camera-photo preprocessing + RapidOCR
│   │   │   ├── reader.py       # PDF (text + links + OCR), DOCX, MD, Image reader
│   │   │   └── parser.py       # Auto-detect, regex, fuzzy-label & section parser
│   │   ├── database.py         # SQLAlchemy engine & local storage config
│   │   ├── models.py           # Submission & AuditLog ORM models
│   │   ├── schemas.py          # Pydantic request/response schemas
│   │   └── main.py             # FastAPI endpoints + inline file serving + CSV export
│   ├── scripts/
│   │   └── generate_test_docs.py
│   └── tests/
│       └── test_extraction_and_api.py
├── frontend/
│   ├── next.config.mjs         # Same-origin /api/* rewrite to FastAPI
│   └── src/
│       ├── app/
│       │   ├── page.tsx        # Upload, Folder Batch Queue & Split-Screen Verify
│       │   ├── admin/page.tsx  # Admin Review Queue, Inspector & Audit Trail
│       │   └── icon.svg        # DocLedger vector favicon
│       └── components/
│           ├── BrandLogo.tsx   # Bespoke DocLedger SVG mark & wordmark
│           └── DocumentPreview.tsx
└── test_documents/             # 10 synthetic test docs (5 PDFs + 5 camera-style images)
```

---

## Quick Start

### 1. Backend (FastAPI — Port `8000`)

```bash
cd backend
python3 -m venv .venv
./.venv/bin/pip install -r requirements.txt
PYTHONPATH=. ./.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (Next.js — Port `3001`)

```bash
cd frontend
npm install
npm run build
npx next start -p 3001
```

Open:
- **Upload & Verify:** `http://localhost:3001`
- **Admin Review Queue:** `http://localhost:3001/admin`

---

## Running Tests

The repository includes 10 generated test documents (`test_documents/`: 5 PDFs including a scanned image-only PDF, plus 5 tilted/shadowed/low-light camera-photo paper images) and 13 automated `pytest` checks:

```bash
cd backend
PYTHONPATH=. ./.venv/bin/pytest -v
```

---

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/extract` | Upload file (`auto` / `admission` / `resume`), store file, return extracted fields & confidence |
| `POST` | `/api/submissions` | Save verified form submission to database (`PENDING`) with initial audit log |
| `GET` | `/api/submissions` | List submissions with `status`, `form_type`, and `search` filters |
| `GET` | `/api/submissions/{id}/file` | Stream stored original file (`inline` by default, `?download=1` for attachment) |
| `PATCH` | `/api/submissions/{id}` | Admin edit fields with automatic field-level diff in `AuditLog` |
| `POST` | `/api/submissions/{id}/review` | Admin `APPROVED` / `REJECTED` decision with reviewer note |
| `GET` | `/api/submissions/export.csv` | Export filtered submissions as UTF-8 CSV |

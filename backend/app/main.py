"""FastAPI backend for zero-cost document auto-fill, verification, storage, and admin review."""

import csv
import hashlib
import io
import mimetypes
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from .database import Base, STORAGE_DIR, engine, get_db
from .extractor import detect_form_type, extract_text_from_file, parse_document
from .models import AuditLog, Submission
from .schemas import (
    ExtractFormType,
    ExtractResponse,
    ReviewAction,
    SubmissionCreate,
    SubmissionOut,
    SubmissionUpdate,
)

Base.metadata.create_all(bind=engine)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".md", ".txt", ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}

app = FastAPI(title="DocFill Review System", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _to_submission_out(sub: Submission) -> SubmissionOut:
    out = SubmissionOut.model_validate(sub)
    out.file_url = f"/api/submissions/{sub.id}/file"
    return out


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.post("/api/extract", response_model=ExtractResponse)
async def extract_document(
    file: UploadFile = File(...),
    form_type: ExtractFormType = Form("auto"),
    db: Session = Depends(get_db),
):
    """Upload PDF, DOCX, MD, or camera image; store file and return auto-filled form data."""
    orig_name = file.filename or "document"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail=f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}")

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    file_hash = hashlib.sha256(content).hexdigest()
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    dest_path = STORAGE_DIR / stored_filename
    dest_path.write_bytes(content)

    mime_type = file.content_type or mimetypes.guess_type(orig_name)[0] or "application/octet-stream"

    try:
        raw_text, extraction_method = extract_text_from_file(dest_path)
        resolved_type = detect_form_type(raw_text) if form_type == "auto" else form_type
        form_data, confidence = parse_document(raw_text, resolved_type)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to extract document: {exc}") from exc

    existing = db.query(Submission).filter(Submission.file_hash == file_hash).first()

    return ExtractResponse(
        form_type=resolved_type,
        stored_filename=stored_filename,
        original_filename=orig_name,
        mime_type=mime_type,
        file_hash=file_hash,
        file_url=f"/api/files/{stored_filename}",
        form_data=form_data,
        confidence=confidence,
        raw_text=raw_text,
        extraction_method=extraction_method,
        duplicate_submission_id=existing.id if existing else None,
    )


@app.get("/api/files/{stored_filename}")
def get_uploaded_file(stored_filename: str, download: bool = Query(False)):
    """Serve stored file inline for preview, or as attachment when download=true."""
    safe_name = Path(stored_filename).name
    target = STORAGE_DIR / safe_name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="File not found.")
    mime, _ = mimetypes.guess_type(str(target))
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=str(target),
        media_type=mime or "application/octet-stream",
        filename=safe_name,
        content_disposition_type=disposition,
    )


@app.post("/api/submissions", response_model=SubmissionOut, status_code=201)
def create_submission(payload: SubmissionCreate, db: Session = Depends(get_db)):
    """Save user-verified form submission into database with PENDING status."""
    safe_name = Path(payload.stored_filename).name
    if not (STORAGE_DIR / safe_name).is_file():
        raise HTTPException(status_code=400, detail="Referenced uploaded file does not exist in storage.")

    sub = Submission(
        form_type=payload.form_type,
        status="PENDING",
        form_data=payload.form_data,
        extracted_data=payload.extracted_data,
        confidence=payload.confidence,
        raw_text=payload.raw_text,
        stored_filename=safe_name,
        original_filename=payload.original_filename,
        mime_type=payload.mime_type,
        file_hash=payload.file_hash,
    )
    db.add(sub)
    db.flush()

    user_edits = {
        k: {"old": payload.extracted_data.get(k, ""), "new": v}
        for k, v in payload.form_data.items()
        if str(payload.extracted_data.get(k, "")) != str(v)
    }
    db.add(
        AuditLog(
            submission_id=sub.id,
            actor="user",
            action="SUBMITTED",
            changes=user_edits or None,
            comment="Submitted after user verification",
        )
    )
    db.commit()
    db.refresh(sub)
    return _to_submission_out(sub)


@app.get("/api/submissions", response_model=List[SubmissionOut])
def list_submissions(
    status: Optional[str] = Query(None),
    form_type: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """List submissions for Admin Dashboard with status, form_type, and text search."""
    q = db.query(Submission)
    if status and status != "ALL":
        q = q.filter(Submission.status == status)
    if form_type and form_type != "ALL":
        q = q.filter(Submission.form_type == form_type)

    rows = q.order_by(Submission.created_at.desc()).all()
    if search:
        needle = search.strip().lower()
        rows = [
            r for r in rows
            if needle in r.original_filename.lower()
            or needle in str(r.form_data).lower()
        ]

    return [_to_submission_out(r) for r in rows]


@app.get("/api/submissions/export.csv")
def export_submissions_csv(
    status: Optional[str] = Query(None),
    form_type: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Export filtered submissions as a clean UTF-8 CSV file."""
    q = db.query(Submission)
    if status and status != "ALL":
        q = q.filter(Submission.status == status)
    if form_type and form_type != "ALL":
        q = q.filter(Submission.form_type == form_type)
    rows = q.order_by(Submission.created_at.desc()).all()

    all_keys: List[str] = []
    for r in rows:
        for k in (r.form_data or {}).keys():
            if k not in all_keys:
                all_keys.append(k)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "status", "form_type", "original_filename", "admin_comment", "created_at", *all_keys])
    for r in rows:
        fd = r.form_data or {}
        writer.writerow([
            r.id,
            r.status,
            r.form_type,
            r.original_filename,
            r.admin_comment or "",
            r.created_at.isoformat(),
            *[fd.get(k, "") for k in all_keys],
        ])

    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="docledger_submissions.csv"'},
    )


@app.get("/api/submissions/{submission_id}", response_model=SubmissionOut)
def get_submission(submission_id: int, db: Session = Depends(get_db)):
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    return _to_submission_out(sub)


@app.get("/api/submissions/{submission_id}/file")
def get_submission_file(submission_id: int, download: bool = Query(False), db: Session = Depends(get_db)):
    """Serve the permanently stored original file inline or as download."""
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")
    target = STORAGE_DIR / Path(sub.stored_filename).name
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Stored file is missing.")
    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=str(target),
        media_type=sub.mime_type,
        filename=sub.original_filename,
        content_disposition_type=disposition,
    )


@app.patch("/api/submissions/{submission_id}", response_model=SubmissionOut)
def admin_edit_submission(submission_id: int, payload: SubmissionUpdate, db: Session = Depends(get_db)):
    """Admin edits submission fields and records exact diff in audit log."""
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")

    old_data = dict(sub.form_data or {})
    new_data = dict(payload.form_data)
    diff = {
        k: {"old": old_data.get(k, ""), "new": new_data.get(k, "")}
        for k in set(old_data.keys()) | set(new_data.keys())
        if str(old_data.get(k, "")) != str(new_data.get(k, ""))
    }

    sub.form_data = new_data
    db.add(
        AuditLog(
            submission_id=sub.id,
            actor="admin",
            action="EDITED",
            changes=diff or None,
            comment=payload.comment or "Edited by admin",
        )
    )
    db.commit()
    db.refresh(sub)
    return _to_submission_out(sub)


@app.post("/api/submissions/{submission_id}/review", response_model=SubmissionOut)
def admin_review_submission(submission_id: int, payload: ReviewAction, db: Session = Depends(get_db)):
    """Admin approves or rejects a submission with optional comment."""
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found.")

    prev_status = sub.status
    sub.status = payload.decision
    sub.admin_comment = payload.comment

    db.add(
        AuditLog(
            submission_id=sub.id,
            actor="admin",
            action=payload.decision,
            changes={"status": {"old": prev_status, "new": payload.decision}},
            comment=payload.comment,
        )
    )
    db.commit()
    db.refresh(sub)
    return _to_submission_out(sub)

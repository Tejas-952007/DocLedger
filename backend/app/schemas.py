"""Pydantic schemas for request/response validation."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

FormType = Literal["admission", "resume"]
ExtractFormType = Literal["auto", "admission", "resume"]
SubmissionStatus = Literal["PENDING", "APPROVED", "REJECTED"]
ReviewDecision = Literal["APPROVED", "REJECTED"]


class ExtractResponse(BaseModel):
    form_type: FormType
    stored_filename: str
    original_filename: str
    mime_type: str
    file_hash: str
    file_url: str
    form_data: Dict[str, Any]
    confidence: Dict[str, Literal["high", "medium", "low"]]
    raw_text: str
    extraction_method: str
    duplicate_submission_id: Optional[int] = None


class SubmissionCreate(BaseModel):
    form_type: FormType
    form_data: Dict[str, Any]
    extracted_data: Dict[str, Any]
    confidence: Dict[str, str]
    raw_text: str = ""
    stored_filename: str
    original_filename: str
    mime_type: str
    file_hash: str


class SubmissionUpdate(BaseModel):
    form_data: Dict[str, Any]
    comment: Optional[str] = None


class ReviewAction(BaseModel):
    decision: ReviewDecision
    comment: Optional[str] = None


class AuditLogOut(BaseModel):
    id: int
    actor: str
    action: str
    changes: Optional[Dict[str, Any]] = None
    comment: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SubmissionOut(BaseModel):
    id: int
    form_type: str
    status: str
    form_data: Dict[str, Any]
    extracted_data: Dict[str, Any]
    confidence: Dict[str, str]
    raw_text: Optional[str] = None
    stored_filename: str
    original_filename: str
    mime_type: str
    file_hash: str
    file_url: str = Field(default="")
    admin_comment: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    audit_logs: List[AuditLogOut] = []

    model_config = {"from_attributes": True}

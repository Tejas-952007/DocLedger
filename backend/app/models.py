"""SQLAlchemy ORM models for submissions and audit logs."""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class Submission(Base):
    __tablename__ = "submissions"

    id = Column(Integer, primary_key=True, index=True)
    form_type = Column(String(32), nullable=False, index=True)  # "admission" | "resume"
    status = Column(String(32), nullable=False, default="PENDING", index=True)  # PENDING | APPROVED | REJECTED
    form_data = Column(JSON, nullable=False)
    extracted_data = Column(JSON, nullable=False)
    confidence = Column(JSON, nullable=False)
    raw_text = Column(Text, nullable=True)

    stored_filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    mime_type = Column(String(128), nullable=False)
    file_hash = Column(String(64), nullable=False, index=True)

    admin_comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=timezone.utc), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=timezone.utc), default=utcnow, onupdate=utcnow, nullable=False)

    audit_logs = relationship("AuditLog", back_populates="submission", cascade="all, delete-orphan", order_by="AuditLog.created_at.desc()")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    submission_id = Column(Integer, ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False, index=True)
    actor = Column(String(64), nullable=False)  # "user" | "admin"
    action = Column(String(64), nullable=False)  # SUBMITTED | EDITED | APPROVED | REJECTED
    changes = Column(JSON, nullable=True)  # {field: {old: ..., new: ...}}
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=timezone.utc), default=utcnow, nullable=False)

    submission = relationship("Submission", back_populates="audit_logs")


from datetime import datetime

from sqlalchemy import Column, Integer, String, Text, DateTime

from app.database import Base


class Prospect(Base):
    __tablename__ = "nexus_prospects"

    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String(255), nullable=False, index=True)
    industry = Column(String(120), nullable=True)
    contact_name = Column(String(255), nullable=True)
    contact_role = Column(String(150), nullable=True)
    email = Column(String(255), nullable=True)
    phone = Column(String(80), nullable=True)
    website = Column(String(500), nullable=True)
    location = Column(String(255), nullable=True)
    source = Column(String(120), default="manual")
    notes = Column(Text, nullable=True)
    score = Column(Integer, default=0, nullable=False)
    status = Column(String(50), default="new", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )


class ContentDraft(Base):
    __tablename__ = "nexus_content_drafts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    platform = Column(String(80), nullable=True)
    content_type = Column(String(80), default="social_post")
    content = Column(Text, nullable=False)
    status = Column(String(50), default="draft", nullable=False)
    approved_by = Column(String(120), nullable=True)
    approved_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False,
    )


class IntelligenceReport(Base):
    __tablename__ = "nexus_intelligence_reports"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    industry = Column(String(120), nullable=True)
    geography = Column(String(150), nullable=True)
    summary = Column(Text, nullable=False)
    findings = Column(Text, nullable=True)
    source_urls = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ApprovalRequest(Base):
    __tablename__ = "nexus_approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    item_type = Column(String(80), nullable=False)
    item_id = Column(Integer, nullable=False)
    requested_action = Column(String(120), nullable=False)
    status = Column(String(50), default="pending", nullable=False)
    requested_by = Column(String(120), default="nexus")
    reviewed_by = Column(String(120), nullable=True)
    review_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    reviewed_at = Column(DateTime, nullable=True)


class AgentRun(Base):
    __tablename__ = "nexus_agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    agent_name = Column(String(120), nullable=False, index=True)
    task_type = Column(String(120), nullable=False)
    status = Column(String(50), default="pending", nullable=False)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    finished_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ModelCall(Base):
    """Operational telemetry for AI calls; never stores prompts or credentials."""
    __tablename__ = "nexus_model_calls"

    id = Column(Integer, primary_key=True, index=True)
    provider = Column(String(80), nullable=False, index=True)
    model = Column(String(160), nullable=False)
    task_type = Column(String(80), nullable=False, index=True)
    status = Column(String(40), nullable=False)
    latency_ms = Column(Integer, nullable=True)
    input_tokens = Column(Integer, nullable=True)
    output_tokens = Column(Integer, nullable=True)
    fallback_used = Column(Integer, default=0, nullable=False)
    error_type = Column(String(120), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

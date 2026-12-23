
from datetime import datetime
import os
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.nexus import models
from app.nexus.security import (
    require_nexus_api_key,
    require_nexus_owner_key,
)
from app.intelligence.core import (
    ask as intelligence_ask, get_catalog, get_health, review_model_available,
)
from app.nexus.agents import (
    market_intelligence,
    score_prospect,
    draft_outreach,
    create_marketing_content,
)


router = APIRouter(
    prefix="/api/v1/nexus",
    tags=["VELTRIC NEXUS"],
    dependencies=[Depends(require_nexus_api_key)],
)


# ============================================================
# DATABASE SESSION
# ============================================================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============================================================
# REQUEST SCHEMAS
# ============================================================

class ProspectCreate(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    industry: Optional[str] = Field(default=None, max_length=120)
    contact_name: Optional[str] = Field(default=None, max_length=255)
    contact_role: Optional[str] = Field(default=None, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    phone: Optional[str] = Field(default=None, max_length=80)
    website: Optional[str] = Field(default=None, max_length=500)
    location: Optional[str] = Field(default="Zimbabwe", max_length=255)
    notes: Optional[str] = None


class ContentCreate(BaseModel):
    topic: str = Field(min_length=1, max_length=255)
    platform: str = Field(default="Facebook", max_length=80)
    audience: str = Field(
        default="Zimbabwean businesses",
        max_length=255,
    )


class IntelligenceCreate(BaseModel):
    industry: str = Field(min_length=1, max_length=120)
    geography: str = Field(default="Zimbabwe", max_length=150)
    context: str = ""


class ReviewRequest(BaseModel):
    decision: str = Field(min_length=1, max_length=20)
    notes: Optional[str] = None


class IntelligenceRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)
    task: str = Field(default="general", pattern="^(general|reasoning|coding|creative|business|fast)$")
    preferred_provider: Optional[Literal["openai"]] = None
    max_tokens: int = Field(default=1800, ge=64, le=8192)
    verify: bool = False


# ============================================================
# HEALTH
# ============================================================

@router.get("/ai/status")
def intelligence_status():
    """Provider readiness without exposing credentials."""
    return get_health()


@router.get("/ai/models")
def intelligence_models():
    """Configured provider/model catalogue; model IDs are environment-driven."""
    return {"models": get_catalog()}


@router.post("/ai/complete")
def intelligence_complete(
    payload: IntelligenceRequest,
    db: Session = Depends(get_db),
):
    """Run a task through the gateway, optionally request an independent review, and audit telemetry."""
    run = models.AgentRun(
        agent_name="intelligence_core",
        task_type=payload.task,
        status="running",
        input_summary=payload.prompt[:1000],
        started_at=datetime.utcnow(),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    try:
        result = intelligence_ask(
            payload.prompt,
            task=payload.task,
            preferred_provider=payload.preferred_provider,
            max_tokens=payload.max_tokens,
        )
        review = None
        review_error = None
        if payload.verify:
            if review_model_available():
                try:
                    review = intelligence_ask(
                        "Review this draft critically. Identify unsupported factual claims, missing assumptions, reasoning gaps, safety issues and concrete corrections. Do not assume the draft is correct.\n\nORIGINAL REQUEST:\n"
                        + payload.prompt + "\n\nDRAFT TO REVIEW:\n" + result["text"],
                        task="verification",
                        model_override=os.getenv("OPENAI_REVIEW_MODEL"),
                        max_tokens=min(payload.max_tokens, 1200),
                    )
                    result["verification"] = {"status": "reviewed_by_separate_model", "provider": "openai", "model": review["model"], "review": review["text"]}
                except Exception as review_exc:
                    review_error = type(review_exc).__name__
                    result["verification"] = {"status": "review_failed", "reason": "The primary response is available, but the optional review model failed."}
            else:
                result["verification"] = {"status": "unavailable", "reason": "Set OPENAI_REVIEW_MODEL to a distinct, tested model ID to enable a second-model review."}
        run.status = "completed"
        run.output_summary = result["text"][:2000]
        run.finished_at = datetime.utcnow()
        db.add(models.ModelCall(
            provider=result["provider"], model=result["model"], task_type=payload.task,
            status="completed", latency_ms=result["latency_ms"],
            input_tokens=_usage_count(result.get("usage", {}), "input"),
            output_tokens=_usage_count(result.get("usage", {}), "output"),
            fallback_used=1 if result["fallback_used"] else 0,
        ))
        if review:
            db.add(models.ModelCall(
                provider=review["provider"], model=review["model"], task_type="verification",
                status="completed", latency_ms=review["latency_ms"],
                input_tokens=_usage_count(review.get("usage", {}), "input"),
                output_tokens=_usage_count(review.get("usage", {}), "output"),
            ))
        elif review_error:
            db.add(models.ModelCall(
                provider="openai", model=os.getenv("OPENAI_REVIEW_MODEL", "unknown"),
                task_type="verification", status="failed", error_type=review_error,
            ))
        db.commit()
        return {"run_id": run.id, **result}
    except Exception as exc:
        db.rollback()
        failed = db.query(models.AgentRun).filter(models.AgentRun.id == run.id).first()
        if failed:
            failed.status = "failed"
            failed.error_message = type(exc).__name__
            failed.finished_at = datetime.utcnow()
            db.add(models.ModelCall(
                provider="gateway", model="unknown", task_type=payload.task,
                status="failed", error_type=type(exc).__name__,
            ))
            db.commit()
        raise HTTPException(status_code=503, detail="Intelligence core could not complete the request. Check provider configuration and availability.") from exc


def _usage_count(usage: dict, direction: str) -> Optional[int]:
    keys = ("input_tokens", "prompt_tokens") if direction == "input" else ("output_tokens", "completion_tokens", "candidatesTokenCount")
    for key in keys:
        value = usage.get(key)
        if isinstance(value, int):
            return value
    return None


@router.get("/ai/metrics")
def intelligence_metrics(db: Session = Depends(get_db)):
    """Return observed operational metrics; costs are intentionally not guessed."""
    calls = db.query(models.ModelCall).order_by(models.ModelCall.created_at.desc()).limit(500).all()
    total = len(calls)
    completed = sum(1 for call in calls if call.status == "completed")
    return {
        "sample_size": total,
        "successful_calls": completed,
        "failed_calls": total - completed,
        "success_rate_percent": round((completed / total) * 100, 1) if total else None,
        "fallback_calls": sum(1 for call in calls if call.fallback_used),
        "observed_latency_ms_average": round(sum(c.latency_ms for c in calls if c.latency_ms is not None) / max(1, sum(1 for c in calls if c.latency_ms is not None))) if any(c.latency_ms is not None for c in calls) else None,
        "token_usage": {
            "input": sum(c.input_tokens or 0 for c in calls),
            "output": sum(c.output_tokens or 0 for c in calls),
        },
        "cost_reporting": "not_available_without_verified_model_price_table",
    }


@router.get("/health")
def nexus_health():
    return {
        "module": "VELTRIC NEXUS",
        "status": "operational",
        "message": "NEXUS API is responding.",
    }


# ============================================================
# DASHBOARD
# ============================================================

@router.get("/dashboard")
def nexus_dashboard(db: Session = Depends(get_db)):
    return {
        "total_prospects": db.query(models.Prospect).count(),
        "content_drafts": db.query(models.ContentDraft).count(),
        "intelligence_reports": db.query(
            models.IntelligenceReport
        ).count(),
        "pending_approvals": db.query(
            models.ApprovalRequest
        ).filter(
            models.ApprovalRequest.status == "pending"
        ).count(),
        "agent_runs": db.query(models.AgentRun).count(),
    }


# ============================================================
# PROSPECT MANAGEMENT
# ============================================================

@router.post("/leads")
def create_prospect(
    payload: ProspectCreate,
    db: Session = Depends(get_db),
):
    prospect = models.Prospect(**payload.dict())

    try:
        db.add(prospect)
        db.commit()
        db.refresh(prospect)

    except Exception:
        db.rollback()
        raise

    return {
        "id": prospect.id,
        "company_name": prospect.company_name,
        "status": prospect.status,
        "message": "Prospect saved successfully.",
    }


@router.get("/leads")
def list_prospects(db: Session = Depends(get_db)):
    prospects = (
        db.query(models.Prospect)
        .order_by(models.Prospect.created_at.desc())
        .all()
    )

    return [
        {
            "id": p.id,
            "company_name": p.company_name,
            "industry": p.industry,
            "contact_name": p.contact_name,
            "phone": p.phone,
            "email": p.email,
            "location": p.location,
            "score": p.score,
            "status": p.status,
        }
        for p in prospects
    ]


@router.post("/leads/{lead_id}/score")
def score_lead(
    lead_id: int,
    db: Session = Depends(get_db),
):
    prospect = (
        db.query(models.Prospect)
        .filter(models.Prospect.id == lead_id)
        .first()
    )

    if not prospect:
        raise HTTPException(404, "Prospect not found.")

    result = score_prospect({
        "industry": prospect.industry,
        "notes": prospect.notes,
        "contact_name": prospect.contact_name,
        "phone": prospect.phone,
        "email": prospect.email,
        "website": prospect.website,
    })

    prospect.score = result["score"]
    prospect.status = result["priority"]

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return result


# ============================================================
# SALES OUTREACH DRAFTS
# ============================================================

@router.post("/leads/{lead_id}/draft-outreach")
def create_outreach_draft(
    lead_id: int,
    db: Session = Depends(get_db),
):
    prospect = (
        db.query(models.Prospect)
        .filter(models.Prospect.id == lead_id)
        .first()
    )

    if not prospect:
        raise HTTPException(404, "Prospect not found.")

    draft = draft_outreach({
        "company_name": prospect.company_name,
        "industry": prospect.industry,
        "contact_name": prospect.contact_name,
        "contact_role": prospect.contact_role,
        "location": prospect.location,
        "notes": prospect.notes,
    })

    content = models.ContentDraft(
        title=f"Sales outreach - {prospect.company_name}",
        platform="direct_outreach",
        content_type="sales_outreach",
        content=draft,
        status="draft",
    )

    try:
        db.add(content)
        db.flush()

        approval = models.ApprovalRequest(
            item_type="content_draft",
            item_id=content.id,
            requested_action="review_sales_outreach",
            status="pending",
        )

        db.add(approval)
        db.commit()
        db.refresh(content)
        db.refresh(approval)

    except Exception:
        db.rollback()
        raise

    return {
        "draft_id": content.id,
        "approval_id": approval.id,
        "company": prospect.company_name,
        "status": "draft",
        "approval_required": True,
        "message": "Outreach drafted. Nothing has been sent.",
    }


# ============================================================
# MARKETING CONTENT
# ============================================================

@router.post("/content/draft")
def create_content_draft(
    payload: ContentCreate,
    db: Session = Depends(get_db),
):
    generated = create_marketing_content(
        topic=payload.topic,
        platform=payload.platform,
        audience=payload.audience,
    )

    content = models.ContentDraft(
        title=payload.topic,
        platform=payload.platform,
        content_type="social_post",
        content=generated,
        status="draft",
    )

    try:
        db.add(content)
        db.flush()

        approval = models.ApprovalRequest(
            item_type="content_draft",
            item_id=content.id,
            requested_action="review_marketing_content",
            status="pending",
        )

        db.add(approval)
        db.commit()
        db.refresh(content)
        db.refresh(approval)

    except Exception:
        db.rollback()
        raise

    return {
        "draft_id": content.id,
        "approval_id": approval.id,
        "platform": payload.platform,
        "status": "draft",
        "approval_required": True,
        "content": generated,
    }


# ============================================================
# MARKET INTELLIGENCE
# ============================================================

@router.post("/intelligence/research")
def research_market(
    payload: IntelligenceCreate,
    db: Session = Depends(get_db),
):
    report_text = market_intelligence(
        industry=payload.industry,
        geography=payload.geography,
        context=payload.context,
    )

    report = models.IntelligenceReport(
        title=f"{payload.industry} market intelligence",
        industry=payload.industry,
        geography=payload.geography,
        summary=report_text,
        findings=report_text,
    )

    try:
        db.add(report)
        db.commit()
        db.refresh(report)

    except Exception:
        db.rollback()
        raise

    return {
        "report_id": report.id,
        "industry": report.industry,
        "geography": report.geography,
        "report": report.summary,
    }


# ============================================================
# APPROVAL MANAGEMENT
# ============================================================

@router.get("/approvals")
def list_approvals(db: Session = Depends(get_db)):
    items = (
        db.query(models.ApprovalRequest)
        .order_by(models.ApprovalRequest.created_at.desc())
        .all()
    )

    return [
        {
            "id": item.id,
            "item_type": item.item_type,
            "item_id": item.item_id,
            "action": item.requested_action,
            "status": item.status,
            "created_at": item.created_at,
        }
        for item in items
    ]


# ============================================================
# OWNER-ONLY APPROVAL REVIEW
# ============================================================

@router.post("/approvals/{approval_id}/review")
def review_approval(
    approval_id: int,
    payload: ReviewRequest,
    owner_authorised: bool = Depends(require_nexus_owner_key),
    db: Session = Depends(get_db),
):
    decision = payload.decision.strip().lower()

    if decision not in ("approved", "rejected"):
        raise HTTPException(
            status_code=400,
            detail="Decision must be approved or rejected.",
        )

    try:
        # Lock the approval record to prevent concurrent reviews.
        approval = (
            db.query(models.ApprovalRequest)
            .filter(models.ApprovalRequest.id == approval_id)
            .with_for_update()
            .first()
        )

        if not approval:
            raise HTTPException(
                status_code=404,
                detail="Approval request not found.",
            )

        if approval.status != "pending":
            raise HTTPException(
                status_code=409,
                detail="This request has already been reviewed.",
            )

        # Only content draft approvals are currently supported.
        if approval.item_type != "content_draft":
            raise HTTPException(
                status_code=400,
                detail="Unsupported approval item type.",
            )

        # Lock and verify the linked content.
        content = (
            db.query(models.ContentDraft)
            .filter(models.ContentDraft.id == approval.item_id)
            .with_for_update()
            .first()
        )

        if not content:
            raise HTTPException(
                status_code=404,
                detail="Linked content draft not found.",
            )

        if content.status != "draft":
            raise HTTPException(
                status_code=409,
                detail="Content draft is no longer awaiting approval.",
            )

        now = datetime.utcnow()

        # Record the owner's decision.
        approval.status = decision
        approval.reviewed_by = "owner"
        approval.review_notes = payload.notes
        approval.reviewed_at = now

        content.status = decision

        if decision == "approved":
            content.approved_by = "owner"
            content.approved_at = now

        # Save both updates in one database transaction.
        db.commit()
        db.refresh(approval)

        return {
            "approval_id": approval.id,
            "decision": decision,
            "message": (
                "Approval recorded. Nothing has been published or sent."
            ),
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


# ============================================================
# COMMAND CENTRE READ APIs
# ============================================================

@router.get("/content")
def list_content(db: Session = Depends(get_db)):
    items = (
        db.query(models.ContentDraft)
        .order_by(models.ContentDraft.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": item.id,
            "title": item.title,
            "platform": item.platform,
            "content_type": item.content_type,
            "content": item.content,
            "status": item.status,
            "created_at": item.created_at,
            "approved_at": item.approved_at,
        }
        for item in items
    ]


@router.get("/intelligence")
def list_intelligence(db: Session = Depends(get_db)):
    items = (
        db.query(models.IntelligenceReport)
        .order_by(models.IntelligenceReport.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": item.id,
            "title": item.title,
            "industry": item.industry,
            "geography": item.geography,
            "summary": item.summary,
            "created_at": item.created_at,
        }
        for item in items
    ]


@router.get("/agents/runs")
def list_agent_runs(db: Session = Depends(get_db)):
    items = (
        db.query(models.AgentRun)
        .order_by(models.AgentRun.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "id": item.id,
            "agent_name": item.agent_name,
            "task_type": item.task_type,
            "status": item.status,
            "input_summary": item.input_summary,
            "output_summary": item.output_summary,
            "error_message": item.error_message,
            "started_at": item.started_at,
            "finished_at": item.finished_at,
            "created_at": item.created_at,
        }
        for item in items
    ]

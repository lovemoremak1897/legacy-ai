from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.nexus import models
from app.nexus.security import (
    require_nexus_api_key,
    require_nexus_owner_key,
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
    industry: Optional[str] = None
    contact_name: Optional[str] = None
    contact_role: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    website: Optional[str] = None
    location: Optional[str] = "Zimbabwe"
    notes: Optional[str] = None


class ContentCreate(BaseModel):
    topic: str
    platform: str = "Facebook"
    audience: str = "Zimbabwean businesses"


class IntelligenceCreate(BaseModel):
    industry: str
    geography: str = "Zimbabwe"
    context: str = ""


class ReviewRequest(BaseModel):
    decision: str
    notes: Optional[str] = None


# ============================================================
# HEALTH
# ============================================================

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

    db.add(prospect)
    db.commit()
    db.refresh(prospect)

    return {
        "id": prospect.id,
        "company_name": prospect.company_name,
        "status": prospect.status,
        "message": "Prospect saved successfully.",
    }


@router.get("/leads")
def list_prospects(db: Session = Depends(get_db)):
    prospects = db.query(
        models.Prospect
    ).order_by(
        models.Prospect.created_at.desc()
    ).all()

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
    prospect = db.query(
        models.Prospect
    ).filter(
        models.Prospect.id == lead_id
    ).first()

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

    db.commit()

    return result


# ============================================================
# SALES OUTREACH DRAFTS
# ============================================================

@router.post("/leads/{lead_id}/draft-outreach")
def create_outreach_draft(
    lead_id: int,
    db: Session = Depends(get_db),
):
    prospect = db.query(
        models.Prospect
    ).filter(
        models.Prospect.id == lead_id
    ).first()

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

    db.add(content)
    db.commit()
    db.refresh(content)

    approval = models.ApprovalRequest(
        item_type="content_draft",
        item_id=content.id,
        requested_action="review_sales_outreach",
        status="pending",
    )

    db.add(approval)
    db.commit()

    return {
        "draft_id": content.id,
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

    db.add(content)
    db.commit()
    db.refresh(content)

    approval = models.ApprovalRequest(
        item_type="content_draft",
        item_id=content.id,
        requested_action="review_marketing_content",
        status="pending",
    )

    db.add(approval)
    db.commit()

    return {
        "draft_id": content.id,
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

    db.add(report)
    db.commit()
    db.refresh(report)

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
    items = db.query(
        models.ApprovalRequest
    ).order_by(
        models.ApprovalRequest.created_at.desc()
    ).all()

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
    decision = payload.decision.lower()

    if decision not in ("approved", "rejected"):
        raise HTTPException(
            400,
            "Decision must be approved or rejected.",
        )

    # Lock approval record during review.
    approval = db.query(
        models.ApprovalRequest
    ).filter(
        models.ApprovalRequest.id == approval_id
    ).with_for_update().first()

    if not approval:
        raise HTTPException(
            404,
            "Approval request not found.",
        )

    if approval.status != "pending":
        raise HTTPException(
            409,
            "This request has already been reviewed.",
        )

    # Reject unsupported approval types.
    if approval.item_type != "content_draft":
        raise HTTPException(
            400,
            "Unsupported approval item type.",
        )

    # Lock and verify the linked content.
    content = db.query(
        models.ContentDraft
    ).filter(
        models.ContentDraft.id == approval.item_id
    ).with_for_update().first()

    if not content:
        raise HTTPException(
            404,
            "The content draft linked to this approval was not found.",
        )

    if content.status != "draft":
        raise HTTPException(
            409,
            "This content draft is no longer awaiting approval.",
        )

    # Record owner's decision.
    approval.status = decision
    approval.reviewed_by = "owner"
    approval.review_notes = payload.notes
    approval.reviewed_at = datetime.utcnow()

    content.status = decision

    if decision == "approved":
        content.approved_by = "owner"
        content.approved_at = datetime.utcnow()

    # Commit both changes atomically.
    try:
        db.commit()
        db.refresh(approval)

    except Exception:
        db.rollback()
        raise

    return {
        "approval_id": approval.id,
        "decision": decision,
        "message": (
            "Approval recorded. This does not publish or send anything."
        ),
    }

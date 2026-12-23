
from typing import Any

from app.ai import ask_legacy


def _run_legacy(prompt: str) -> str:
    """Run a task through the existing LEGACY AI engine."""
    result = ask_legacy(prompt)

    if not isinstance(result, str):
        return str(result)

    return result.strip()


def market_intelligence(
    industry: str,
    geography: str = "Zimbabwe",
    context: str = "",
) -> str:
    """Analyse a market and identify potential Veltric opportunities."""

    prompt = f"""
DOMAIN: refrigeration

You are the VELTRIC NEXUS Market Intelligence Agent.

Business: Veltric Solutions.
Industry: Commercial refrigeration and HVAC.
Geography: {geography}
Target sector: {industry}

Additional context:
{context}

Produce a structured intelligence brief covering:
1. Industry characteristics and refrigeration needs.
2. Likely customer problems.
3. Potential service opportunities for Veltric.
4. Relevant decision-maker roles.
5. Suggested commercial approach.
6. Information that still needs verification.

Do not invent companies, contacts, statistics or market facts.
Clearly distinguish assumptions from verified information.
"""

    return _run_legacy(prompt)


def score_prospect(prospect: dict[str, Any]) -> dict[str, Any]:
    """Score a prospect using transparent qualification criteria."""

    score = 0
    reasons = []

    industry = str(prospect.get("industry", "")).lower()
    notes = str(prospect.get("notes", "")).lower()
    contact = prospect.get("contact_name")
    phone = prospect.get("phone")
    email = prospect.get("email")
    website = prospect.get("website")

    target_industries = [
        "hospital", "hotel", "supermarket",
        "food", "manufacturing", "restaurant",
        "cold storage", "dairy"
    ]

    if any(term in industry for term in target_industries):
        score += 30
        reasons.append("Relevant target industry")

    if any(term in notes for term in [
        "cold room", "compressor", "maintenance",
        "refrigeration", "hvac", "freezer"
    ]):
        score += 30
        reasons.append("Identified refrigeration requirement")

    if contact:
        score += 15
        reasons.append("Contact person identified")

    if phone or email:
        score += 15
        reasons.append("Contact channel available")

    if website:
        score += 10
        reasons.append("Website available for further research")

    score = min(score, 100)

    if score >= 70:
        priority = "high"
    elif score >= 40:
        priority = "medium"
    else:
        priority = "low"

    return {
        "score": score,
        "priority": priority,
        "reasons": reasons,
    }


def draft_outreach(prospect: dict[str, Any]) -> str:
    """Prepare personalised sales outreach for owner review."""

    prompt = f"""
DOMAIN: business

You are the VELTRIC NEXUS Lead Generation Agent.

Prepare a professional first-contact sales message.

Veltric Solutions provides:
- Commercial refrigeration.
- Cold-room installation and maintenance.
- Air conditioning and HVAC.
- Compressor servicing.
- Refrigeration spares.
- Preventive maintenance contracts.

Prospect information:
Company: {prospect.get("company_name", "Unknown")}
Industry: {prospect.get("industry", "Unknown")}
Contact: {prospect.get("contact_name", "Not supplied")}
Role: {prospect.get("contact_role", "Not supplied")}
Location: {prospect.get("location", "Zimbabwe")}
Notes: {prospect.get("notes", "No additional information")}

Create:
1. A suitable subject line.
2. A personalised introductory message.
3. A clear commercial value proposition.
4. One simple call to action.

Do not invent a relationship, previous meeting,
customer history or confirmed equipment problem.

This is a DRAFT. Do not send it.
"""

    return _run_legacy(prompt)


def create_marketing_content(
    topic: str,
    platform: str = "Facebook",
    audience: str = "Zimbabwean businesses",
) -> str:
    """Generate a marketing content draft for Veltric."""

    prompt = f"""
DOMAIN: refrigeration

You are the VELTRIC NEXUS Content Creation Agent.

Brand: Veltric Solutions.
Tagline: "Problems happen. Solutions are what we do."

Platform: {platform}
Audience: {audience}
Campaign topic: {topic}

Brand personality:
Professional, technically credible, commercially aware
and occasionally witty through the Mr Veltric character.

Create:
1. A strong opening hook.
2. The main marketing message.
3. A practical customer benefit.
4. A clear call to action.
5. Relevant hashtags.

Use Zimbabwean business context.
Avoid fabricated testimonials, customer claims,
guaranteed savings or unsupported technical claims.

Return content as a DRAFT for owner approval.
Do not publish.
"""

    return _run_legacy(prompt)

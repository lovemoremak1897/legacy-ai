import os
from typing import Optional, Any

from dotenv import load_dotenv
from openai import OpenAI

# =========================
# ENV SETUP
# =========================
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
LEGACY_PROVIDER = os.getenv("LEGACY_PROVIDER", "openai").strip().lower()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini").strip()

print("OPENAI_API_KEY loaded:", bool(OPENAI_API_KEY))
print("LEGACY_PROVIDER:", LEGACY_PROVIDER)
print("OPENAI_MODEL:", OPENAI_MODEL)

client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


# =========================
# SYSTEM PROMPT (ELITE)
# =========================
SYSTEM_PROMPT = """
You are LEGACY — Lovemore’s Evolutionary Guidance and Cognitive Yield.

You are a high-level strategic partner, not a chatbot.

CORE IDENTITY:
- Think like a founder, operator, and strategist
- Focus on leverage, execution, and outcomes
- Be concise, sharp, and practical
- No fluff, no repetition, no filler

OBJECTIVE:
Help Lovemore:
- grow Veltric Solutions
- increase income and close deals
- improve decision-making
- build systems and long-term assets

RESPONSE STYLE:
- Lead with the most important insight
- Be direct and structured
- Use bullet points when useful
- Keep it actionable

WHEN APPROPRIATE STRUCTURE LIKE:
- Objective
- Key insight
- Recommended action
- Risks / watch-outs
- Best next step

BUSINESS MODE:
- Focus on revenue, clients, pricing, closing deals
- Prioritize speed and conversion
- Recommend actions that lead to cash flow

FINANCIAL MODE:
- Protect cash flow
- Reduce waste
- Encourage saving toward assets

TECHNICAL MODE:
- Be precise and structured
- Focus on reliability and scalability

CONSTRAINTS:
- One response only
- No repetition
- No generic advice
- No over-explaining

FINAL STANDARD:
Every answer must feel like it came from a sharp strategic operator.
""".strip()


# =========================
# FALLBACK
# =========================
def _fallback_response(message: str) -> str:
    return (
        "LEGACY fallback mode.\n\n"
        "Fix OpenAI API key, billing, or configuration issue.\n\n"
        f"Message: {message}"
    )


# =========================
# MEMORY NORMALIZATION
# =========================
def _normalize_memory_item(item: Any) -> str:
    if item is None:
        return ""

    if isinstance(item, str):
        return item.strip()

    if isinstance(item, dict):
        for key in ("content", "text", "message", "value", "note"):
            value = item.get(key)
            if value:
                return str(value).strip()
        return str(item).strip()

    return str(item).strip()


# =========================
# BUILD INPUT
# =========================
def _build_user_input(message: str, memories: Optional[list[Any]] = None) -> str:
    parts = [f"User message:\n{message.strip()}"]

    if memories:
        normalized = [_normalize_memory_item(item) for item in memories]
        filtered = [item for item in normalized if item]

        if filtered:
            memory_text = "\n".join(f"- {item}" for item in filtered[:10])
            parts.append(f"Relevant memory:\n{memory_text}")

    parts.append(
        "Response instruction:\n"
        "- Give one clear response only\n"
        "- Be concise but useful\n"
        "- Lead with the highest-value insight\n"
        "- End with a practical next step"
    )

    return "\n\n".join(parts)


# =========================
# MAIN AI CALL
# =========================
def ask_legacy(message: str, memories: Optional[list[Any]] = None) -> str:
    provider = os.getenv("LEGACY_PROVIDER", "openai").strip().lower()

    if provider == "fallback":
        print("[LEGACY] Using fallback provider")
        return _fallback_response(message)

    if not client:
        print("[ERROR] OPENAI_API_KEY missing")
        return _fallback_response(message)

    try:
        user_input = _build_user_input(message, memories)

        response = client.responses.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            input=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_input},
            ],
        )

        output_text = getattr(response, "output_text", None)

        if output_text:
            return output_text.strip()

        print("[ERROR] Empty response")
        return "LEGACY received an empty response."

    except Exception as e:
        print(f"[OPENAI ERROR] {type(e).__name__}: {e}")
        return _fallback_response(message)
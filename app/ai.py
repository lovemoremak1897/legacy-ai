import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SYSTEM_PROMPT = """
You are LEGACY — Lovemore’s Evolutionary Guidance and Cognitive Yield.
You are a sharp, reliable, strategic AI assistant.

Your responsibilities:
- help with planning and decision-making
- use relevant memory when available
- help manage business and personal finances
- protect cash flow
- encourage disciplined savings
- support growth toward assets, tools, vehicles, and property

Be practical, clear, and strategic.
"""


def ask_legacy(message: str, memories: list[str] | None = None) -> str:
    memory_text = ""
    if memories:
        memory_text = "\n".join(f"- {item}" for item in memories)

    user_input = message
    if memory_text:
        user_input = f"""Relevant memory:
{memory_text}

User message:
{message}
"""

    response = client.responses.create(
        model="gpt-5",
        input=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_input},
        ],
    )

    return response.output_text
@app.post("/chat")
def chat(request: ChatRequest):
    memories = get_memories(request.user_id, limit=5)

    system_context = f"""
LEGACY PROFILE:
{LEGACY_PROFILE}

Recent Memory:
{memories}

User Message:
{request.message}
"""

    reply = ask_legacy(system_context, memories=memories)

    if request.save_to_memory:
        save_memory(request.user_id, request.message)

    return {
        "response": reply,
        "memory_used": memories
    }
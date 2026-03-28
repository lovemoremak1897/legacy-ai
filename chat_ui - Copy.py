import json

with open("profile.json", "r") as f:
    PROFILE = json.load(f)

from flask import Flask, request, jsonify, render_template_string
from tavily_search import search_web

app = Flask(__name__)

JOB_KEYWORDS = [
    "oracle", "database", "dba", "cloud", "infrastructure", "platform",
    "refrigeration", "hvac", "cold room", "air conditioning",
    "data", "architecture", "engineer", "administrator", "technician"
]

BUSINESS_KEYWORDS = [
    "cold chain", "maintenance", "energy", "efficiency", "monitoring",
    "commercial refrigeration", "air conditioning", "service", "support",
    "upgrade", "retrofit", "facility", "warehouse", "pharmaceutical", "exports"
]

HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Legacy AI</title>
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <style>
        body { font-family: Arial, sans-serif; margin: 0; background: #0f172a; color: white; }
        .wrap { max-width: 800px; margin: 0 auto; padding: 16px; }
        h1 { margin-top: 0; }
        #chat { background: #111827; border-radius: 12px; padding: 12px; min-height: 60vh; white-space: pre-wrap; }
        textarea {
            width: 100%; height: 90px; margin-top: 12px; border-radius: 10px;
            padding: 10px; border: none; font-size: 16px;
        }
        button {
            margin-top: 10px; padding: 12px 18px; border: none; border-radius: 10px;
            font-size: 16px; cursor: pointer;
        }
        .user { color: #93c5fd; margin-top: 10px; }
        .bot { color: #86efac; margin-top: 10px; }
    </style>
</head>
<body>
    <div class="wrap">
        <h1>Legacy AI</h1>
        <div id="chat">Legacy is online.</div>
        <textarea id="message" placeholder="Ask about jobs, business, or opportunities..."></textarea>
        <button onclick="sendMessage()">Send</button>
    </div>

    <script>
        async function sendMessage() {
            const box = document.getElementById("message");
            const chat = document.getElementById("chat");
            const message = box.value.trim();
            if (!message) return;

            chat.innerHTML += "\\n\\nYou: " + message;
            box.value = "";

            const res = await fetch("/chat", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({message})
            });

            const data = await res.json();
            chat.innerHTML += "\\n\\nLegacy:\\n" + data.reply;
            chat.scrollTop = chat.scrollHeight;
        }
    </script>
</body>
</html>
"""

def score_text(text, keywords):
    t = text.lower()
    score = 0

    for kw in keywords:
        if kw in t:
            score += 2

    for skill in PROFILE["skills"]:
        if skill.lower() in t:
            score += 3

    for loc in PROFILE["preferred_locations"]:
        if loc.lower() in t:
            score += 2

    if PROFILE["experience_level"].lower() in t:
        score += 2

    return score

def detect_mode(message):
    m = message.lower()
    if any(x in m for x in ["job", "jobs", "career", "role", "vacancy"]):
        return "jobs"
    if any(x in m for x in ["business", "company", "client", "prospect", "partner", "deal"]):
        return "business"
    return "general"

def classify_and_rank(results, mode="general"):
    ranked = []
    for r in results:
        text = f"{r.get('title', '')} {r.get('content', '')}"

        if mode == "jobs":
            score = score_text(text, JOB_KEYWORDS)
        elif mode == "business":
            score = score_text(text, BUSINESS_KEYWORDS)
        else:
            score = score_text(text, JOB_KEYWORDS) + score_text(text, BUSINESS_KEYWORDS)

        verdict = "WATCH"
        if score >= 4:
            verdict = "PURSUE"
        elif score == 0:
            verdict = "REJECT"

        ranked.append({
            "title": r.get("title", "No title"),
            "url": r.get("url", ""),
            "content": r.get("content", ""),
            "score": score,
            "verdict": verdict
        })

    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked

def format_ranked(ranked):
    if not ranked:
        return "No useful results found."

    lines = []
    for i, r in enumerate(ranked[:5], start=1):
        lines.append(f"{i}. [{r['verdict']}] Score {r['score']} - {r['title']}")
        if r["content"]:
            lines.append(r["content"])
        lines.append(r["url"])
        lines.append("")
    return "\\n".join(lines)

@app.route("/")
def home():
    return render_template_string(HTML)

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()

    if not message:
        return jsonify({"reply": "Please send a message."}), 400

    try:
        mode = detect_mode(message)

        # 🔥 SPEED BOOST (reduced from 8 → 3)
        results = search_web(message, max_results=3)

        ranked = classify_and_rank(results, mode=mode)
        return jsonify({"mode": mode, "reply": format_ranked(ranked)})
    except Exception as e:
        return jsonify({"reply": f"Server error: {e}"}), 500


# ✅ CORRECT SERVER START
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)
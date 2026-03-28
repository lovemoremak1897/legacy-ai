from flask import Flask, request, jsonify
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

def score_text(text, keywords):
    t = text.lower()
    score = 0
    for kw in keywords:
        if kw in t:
            score += 1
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
    return "\n".join(lines)

@app.route("/")
def home():
    return "Legacy AI is online"

@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()

    if not message:
        return jsonify({"reply": "Please send a message."}), 400

    try:
        mode = detect_mode(message)
        results = search_web(message, max_results=8)
        ranked = classify_and_rank(results, mode=mode)

        return jsonify({
            "mode": mode,
            "reply": format_ranked(ranked[:5])
        })
    except Exception as e:
        return jsonify({"reply": f"Server error: {e}"}), 500

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)
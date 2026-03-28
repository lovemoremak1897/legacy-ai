from flask import Flask, request, render_template_string, session, redirect, url_for
import requests

app = Flask(__name__)
app.secret_key = "change-this-to-a-long-random-secret-key"

BACKEND_URL = "http://127.0.0.1:8000"
CHAT_URL = f"{BACKEND_URL}/chat"
SESSION_ID = "lovemore-main"

HTML = """
<!doctype html>
<html>
<head>
    <title>LEGACY</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 900px;
            margin: 20px auto;
            padding: 16px;
            background: #111;
            color: #fff;
        }
        h1 { margin-bottom: 6px; }
        .sub { color: #bbb; margin-bottom: 18px; }
        .box {
            background: #1b1b1b;
            padding: 18px;
            border-radius: 14px;
        }
        .chat-window {
            min-height: 320px;
            max-height: 60vh;
            overflow-y: auto;
            padding: 10px;
            background: #151515;
            border-radius: 12px;
            margin-bottom: 16px;
        }
        .msg {
            margin-bottom: 14px;
            padding: 12px 14px;
            border-radius: 12px;
            white-space: pre-wrap;
            line-height: 1.45;
        }
        .user {
            background: #2b2b2b;
            margin-left: 60px;
        }
        .legacy {
            background: #1d2d45;
            margin-right: 60px;
        }
        .label {
            font-size: 12px;
            color: #cfcfcf;
            margin-bottom: 6px;
            font-weight: bold;
        }
        .meta {
            font-size: 12px;
            color: #aeb7c2;
            margin-top: 8px;
        }
        form {
            display: flex;
            gap: 10px;
            align-items: stretch;
        }
        textarea {
            flex: 1;
            min-height: 80px;
            padding: 12px;
            border-radius: 10px;
            border: none;
            font-size: 15px;
            resize: vertical;
        }
        .buttons {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        button, .btn-link {
            padding: 12px 16px;
            border: none;
            border-radius: 10px;
            background: #2d7ff9;
            color: white;
            font-size: 15px;
            cursor: pointer;
            text-decoration: none;
            text-align: center;
        }
        .secondary {
            background: #444;
        }
        .error {
            margin-top: 12px;
            padding: 12px;
            border-radius: 10px;
            background: #4a1f1f;
            white-space: pre-wrap;
        }
    </style>
</head>
<body>
    <h1>LEGACY</h1>
    <div class="sub">Lovemore’s Evolutionary Guidance and Cognitive Yield</div>

    <div class="box">
        <div class="chat-window">
            {% if history %}
                {% for item in history %}
                    <div class="msg user">
                        <div class="label">You</div>
                        <div>{{ item.user_message }}</div>
                    </div>
                    <div class="msg legacy">
                        <div class="label">Legacy</div>
                        <div>{{ item.legacy_response }}</div>
                        <div class="meta">
                            Provider: {{ item.provider }}
                            {% if item.context_used %}<br>Context: {{ item.context_used | join(', ') }}{% endif %}
                        </div>
                    </div>
                {% endfor %}
            {% else %}
                <div class="msg legacy">
                    <div class="label">Legacy</div>
                    <div>Legacy is online. Start the conversation.</div>
                </div>
            {% endif %}
        </div>

        <form method="post" action="/send">
            <textarea name="message" placeholder="Talk to Legacy...">{{ draft_message }}</textarea>
            <div class="buttons">
                <button type="submit">Send</button>
                <a class="btn-link secondary" href="/clear">Clear chat</a>
            </div>
        </form>

        {% if error %}
        <div class="error">{{ error }}</div>
        {% endif %}
    </div>
</body>
</html>
"""


def get_backend_history():
    try:
        r = requests.get(f"{BACKEND_URL}/conversations/{SESSION_ID}", timeout=30)
        data = r.json()
        if r.ok:
            return data.get("items", []), None
        return [], data.get("detail", "Could not load conversation history.")
    except Exception as e:
        return [], f"Could not reach Legacy backend: {e}"


@app.route("/", methods=["GET"])
def home():
    history, error = get_backend_history()
    return render_template_string(
        HTML,
        history=history,
        draft_message="",
        error=error,
    )


@app.route("/send", methods=["POST"])
def send():
    message = request.form.get("message", "").strip()

    if not message:
        history, _ = get_backend_history()
        return render_template_string(
            HTML,
            history=history,
            draft_message="",
            error="Please type a message first.",
        )

    try:
        r = requests.post(
            CHAT_URL,
            json={"session_id": SESSION_ID, "message": message},
            timeout=60,
        )
        data = r.json()

        if r.ok:
            return redirect(url_for("home"))

        history, _ = get_backend_history()
        return render_template_string(
            HTML,
            history=history,
            draft_message=message,
            error=data.get("detail", "Unknown error from Legacy backend."),
        )

    except Exception as e:
        history, _ = get_backend_history()
        return render_template_string(
            HTML,
            history=history,
            draft_message=message,
            error=f"Could not reach Legacy backend: {e}",
        )


@app.route("/clear", methods=["GET"])
def clear():
    try:
        requests.delete(f"{BACKEND_URL}/conversations/{SESSION_ID}", timeout=30)
    except Exception:
        pass
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

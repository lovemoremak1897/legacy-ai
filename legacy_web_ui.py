from flask import Flask, request, render_template_string, redirect, url_for
import requests

app = Flask(__name__)
app.secret_key = "change-this-to-a-long-random-secret-key"

BACKEND_URL = "http://127.0.0.1:8000"
CHAT_URL = f"{BACKEND_URL}/chat"
PEOPLE_URL = f"{BACKEND_URL}/people"
PEOPLE_RESEARCH_URL = f"{PEOPLE_URL}/research"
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
            max-width: 1200px;
            margin: 20px auto;
            padding: 16px;
            background: #111;
            color: #fff;
        }
        h1 { margin-bottom: 6px; }
        .sub { color: #bbb; margin-bottom: 18px; }
        .layout {
            display: grid;
            grid-template-columns: 1.5fr 1fr;
            gap: 18px;
        }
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
        textarea, input {
            width: 100%;
            padding: 12px;
            border-radius: 10px;
            border: none;
            font-size: 15px;
            box-sizing: border-box;
        }
        textarea {
            flex: 1;
            min-height: 80px;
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
            display: inline-block;
        }
        .secondary {
            background: #444;
        }
        .danger {
            background: #8b2d2d;
        }
        .error {
            margin-top: 12px;
            padding: 12px;
            border-radius: 10px;
            background: #4a1f1f;
            white-space: pre-wrap;
        }
        .success {
            margin-top: 12px;
            padding: 12px;
            border-radius: 10px;
            background: #1f4a2a;
            white-space: pre-wrap;
        }
        .section-title {
            margin: 0 0 10px 0;
            font-size: 18px;
        }
        .person-list {
            display: flex;
            flex-direction: column;
            gap: 10px;
            max-height: 220px;
            overflow-y: auto;
            margin-bottom: 14px;
        }
        .person-card {
            background: #151515;
            border-radius: 10px;
            padding: 12px;
        }
        .person-name {
            font-weight: bold;
            margin-bottom: 4px;
        }
        .person-meta {
            color: #bbb;
            font-size: 13px;
        }
        .brief-box {
            background: #151515;
            border-radius: 12px;
            padding: 14px;
            margin-top: 14px;
        }
        .insight-item, .action-item {
            background: #202020;
            padding: 10px;
            border-radius: 10px;
            margin-bottom: 8px;
        }
        .tiny {
            font-size: 12px;
            color: #b9c0cc;
            margin-top: 4px;
        }
        .stack {
            display: flex;
            flex-direction: column;
            gap: 10px;
        }
        @media (max-width: 900px) {
            .layout {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>
<body>
    <h1>LEGACY</h1>
    <div class="sub">Lovemore’s Evolutionary Guidance and Cognitive Yield</div>

    <div class="layout">
        <div class="box">
            <div class="section-title">Chat</div>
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

            {% if chat_error %}
            <div class="error">{{ chat_error }}</div>
            {% endif %}
        </div>

        <div class="box">
            <div class="section-title">People Intelligence</div>

            <form method="post" action="/people/research" class="stack" style="margin-bottom: 14px; padding: 12px; background:#151515; border-radius:12px;">
                <input type="text" name="name" placeholder="Research person from the web" required>
                <input type="text" name="company_hint" placeholder="Company hint (optional)">
                <input type="text" name="role_hint" placeholder="Role hint (optional)">
                <input type="text" name="country_hint" placeholder="Country hint (optional)">
                <label style="font-size:13px; color:#bbb;"><input type="checkbox" name="save_to_people" value="1" style="width:auto; margin-right:8px;"> Save result into people database</label>
                <button type="submit">Research live on the web</button>
            </form>

            <form method="get" action="/people/search" class="stack" style="margin-bottom: 12px;">
                <input type="text" name="q" placeholder="Search person by name..." value="{{ search_query }}">
                <button type="submit">Search</button>
            </form>

            <div class="person-list">
                {% for person in people %}
                <div class="person-card">
                    <div class="person-name">{{ person.name }}</div>
                    <div class="person-meta">
                        {{ person.role or 'No role' }}{% if person.company %} · {{ person.company }}{% endif %}
                        <br>Importance: {{ person.importance_score }}/10
                    </div>
                    <div style="margin-top:10px; display:flex; gap:8px; flex-wrap:wrap;">
                        <a class="btn-link" href="/people/{{ person.id }}/brief">Open brief</a>
                    </div>
                </div>
                {% endfor %}
            </div>

            <form method="post" action="/people/create" class="stack" style="margin-top: 14px;">
                <input type="text" name="name" placeholder="Name" required>
                <input type="text" name="company" placeholder="Company">
                <input type="text" name="role" placeholder="Role">
                <input type="text" name="location" placeholder="Location">
                <input type="text" name="relationship_type" placeholder="Relationship type (business, client, partner...)">
                <input type="number" name="importance_score" min="1" max="10" value="5" placeholder="Importance score">
                <textarea name="notes" placeholder="Notes"></textarea>
                <button type="submit">Create person</button>
            </form>

            {% if people_message %}
            <div class="success">{{ people_message }}</div>
            {% endif %}
            {% if people_error %}
            <div class="error">{{ people_error }}</div>
            {% endif %}

            {% if research_brief %}
            <div class="brief-box">
                <div class="section-title" style="font-size:16px;">Live Research Brief</div>
                <div><strong>{{ research_brief.name }}</strong></div>
                <div class="tiny" style="margin-top:6px;">{{ research_brief.why_it_matters }}</div>
                <div class="tiny" style="margin-top:6px;">Query used: {{ research_brief.query_used }}</div>
                <div class="tiny" style="margin-top:6px;">Confidence: {{ research_brief.confidence }} · Results: {{ research_brief.result_count }}</div>

                <div style="margin-top:12px;"><strong>Top findings</strong></div>
                {% if research_brief.top_insights %}
                    {% for item in research_brief.top_insights %}
                    <div class="insight-item">
                        <div class="tiny" style="font-size:14px; color:#fff;">{{ item }}</div>
                    </div>
                    {% endfor %}
                {% else %}
                    <div class="tiny">No useful public results found.</div>
                {% endif %}

                <div style="margin-top:12px;"><strong>Sources</strong></div>
                {% if research_brief.sources %}
                    {% for src in research_brief.sources %}
                    <div class="action-item">
                        <div><strong>{{ src.title }}</strong></div>
                        <div class="tiny">{{ src.description }}</div>
                        <div class="tiny">{{ src.url }}</div>
                    </div>
                    {% endfor %}
                {% else %}
                    <div class="tiny">No sources available.</div>
                {% endif %}

                <div style="margin-top:12px;"><strong>Recommended next move</strong></div>
                <div class="tiny" style="font-size:14px; color:#fff;">{{ research_brief.recommended_next_move }}</div>
                {% if research_saved_person_id %}
                <div class="success" style="margin-top:12px;">Saved to people database as ID {{ research_saved_person_id }}.</div>
                {% endif %}
            </div>
            {% endif %}

            {% if brief %}
            <div class="brief-box">
                <div class="section-title" style="font-size:16px;">Brief</div>
                <div><strong>{{ brief.headline }}</strong></div>
                <div class="tiny" style="margin-top:6px;">Why it matters: {{ brief.why_it_matters }}</div>

                <div style="margin-top:12px;"><strong>Top insights</strong></div>
                {% if brief.top_insights %}
                    {% for item in brief.top_insights %}
                    <div class="insight-item">
                        <div><strong>{{ item.insight_type|capitalize }}</strong> · Priority {{ item.priority_score }}/10</div>
                        <div class="tiny">{{ item.insight_text }}</div>
                    </div>
                    {% endfor %}
                {% else %}
                    <div class="tiny">No insights yet.</div>
                {% endif %}

                <div style="margin-top:12px;"><strong>Open actions</strong></div>
                {% if brief.open_actions %}
                    {% for item in brief.open_actions %}
                    <div class="action-item">
                        <div>{{ item.action_text }}</div>
                        {% if item.due_date %}<div class="tiny">Due: {{ item.due_date }}</div>{% endif %}
                    </div>
                    {% endfor %}
                {% else %}
                    <div class="tiny">No open actions yet.</div>
                {% endif %}

                <div style="margin-top:12px;"><strong>Next move</strong></div>
                <div class="tiny" style="font-size:14px; color:#fff;">{{ brief.next_move }}</div>

                <form method="post" action="/people/{{ selected_person_id }}/insight" class="stack" style="margin-top:16px;">
                    <input type="text" name="insight_type" placeholder="Insight type (opportunity, risk, context...)" required>
                    <textarea name="insight_text" placeholder="Add a sharp insight" required></textarea>
                    <input type="number" name="priority_score" min="1" max="10" value="5">
                    <button type="submit">Add insight</button>
                </form>

                <form method="post" action="/people/{{ selected_person_id }}/action" class="stack" style="margin-top:12px;">
                    <textarea name="action_text" placeholder="Add a next action" required></textarea>
                    <input type="text" name="due_date" placeholder="Due date (optional, e.g. 2026-03-22)">
                    <button type="submit">Add action</button>
                </form>
            </div>
            {% endif %}
        </div>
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


def get_people():
    try:
        r = requests.get(PEOPLE_URL, timeout=30)
        data = r.json()
        if r.ok:
            return data.get("items", []), None
        return [], data.get("detail", "Could not load people.")
    except Exception as e:
        return [], f"Could not reach Legacy backend: {e}"


def search_people_by_name(name_query: str):
    people, error = get_people()
    if error:
        return [], error
    q = name_query.strip().lower()
    if not q:
        return people, None
    results = [p for p in people if q in p.get("name", "").lower()]
    return results, None


def get_brief(person_id: int):
    try:
        r = requests.get(f"{PEOPLE_URL}/{person_id}/brief", timeout=30)
        data = r.json()
        if r.ok:
            return data.get("brief"), None
        return None, data.get("detail", "Could not load brief.")
    except Exception as e:
        return None, f"Could not reach Legacy backend: {e}"


def render_page(draft_message="", chat_error=None, people_message=None, people_error=None, search_query="", selected_person_id=None, research_brief=None, research_saved_person_id=None):
    history, history_error = get_backend_history()
    people, people_load_error = get_people() if not search_query else search_people_by_name(search_query)

    brief = None
    brief_error = None
    if selected_person_id:
        brief, brief_error = get_brief(selected_person_id)

    combined_people_error = people_error or people_load_error or brief_error
    combined_chat_error = chat_error or history_error

    return render_template_string(
        HTML,
        history=history,
        draft_message=draft_message,
        chat_error=combined_chat_error,
        people=people,
        people_message=people_message,
        people_error=combined_people_error,
        search_query=search_query,
        brief=brief,
        selected_person_id=selected_person_id,
        research_brief=research_brief,
        research_saved_person_id=research_saved_person_id,
    )


@app.route("/", methods=["GET"])
def home():
    return render_page()


@app.route("/send", methods=["POST"])
def send():
    message = request.form.get("message", "").strip()
    if not message:
        return render_page(chat_error="Please type a message first.")

    try:
        r = requests.post(CHAT_URL, json={"session_id": SESSION_ID, "message": message}, timeout=60)
        data = r.json()
        if r.ok:
            return redirect(url_for("home"))
        return render_page(draft_message=message, chat_error=data.get("detail", "Unknown error from Legacy backend."))
    except Exception as e:
        return render_page(draft_message=message, chat_error=f"Could not reach Legacy backend: {e}")


@app.route("/clear", methods=["GET"])
def clear():
    try:
        requests.delete(f"{BACKEND_URL}/conversations/{SESSION_ID}", timeout=30)
    except Exception:
        pass
    return redirect(url_for("home"))


@app.route("/people/search", methods=["GET"])
def people_search():
    query = request.args.get("q", "").strip()
    return render_page(search_query=query)


@app.route("/people/create", methods=["POST"])
def people_create():
    payload = {
        "name": request.form.get("name", "").strip(),
        "company": request.form.get("company", "").strip() or None,
        "role": request.form.get("role", "").strip() or None,
        "location": request.form.get("location", "").strip() or None,
        "relationship_type": request.form.get("relationship_type", "").strip() or None,
        "importance_score": int(request.form.get("importance_score", 5)),
        "status": "active",
        "source": "web-ui",
        "notes": request.form.get("notes", "").strip() or None,
    }

    try:
        r = requests.post(PEOPLE_URL, json=payload, timeout=30)
        data = r.json()
        if r.ok:
            person = data.get("person", {})
            return render_page(people_message=f"Created person: {person.get('name', 'Unknown')}", selected_person_id=person.get("id"))
        return render_page(people_error=data.get("detail", "Could not create person."))
    except Exception as e:
        return render_page(people_error=f"Could not reach Legacy backend: {e}")


@app.route("/people/research", methods=["POST"])
def people_research():
    payload = {
        "name": request.form.get("name", "").strip(),
        "company_hint": request.form.get("company_hint", "").strip() or None,
        "role_hint": request.form.get("role_hint", "").strip() or None,
        "country_hint": request.form.get("country_hint", "").strip() or None,
        "save_to_people": bool(request.form.get("save_to_people")),
        "importance_score": 5,
        "relationship_type": "public-research",
    }
    try:
        r = requests.post(PEOPLE_RESEARCH_URL, json=payload, timeout=60)
        data = r.json()
        if r.ok:
            return render_page(
                people_message="Live research completed.",
                research_brief=data.get("brief"),
                research_saved_person_id=data.get("saved_person_id"),
            )
        return render_page(people_error=data.get("detail", "Could not research person."))
    except Exception as e:
        return render_page(people_error=f"Could not reach Legacy backend: {e}")


@app.route("/people/<int:person_id>/brief", methods=["GET"])
def people_brief(person_id: int):
    return render_page(selected_person_id=person_id)


@app.route("/people/<int:person_id>/insight", methods=["POST"])
def people_add_insight(person_id: int):
    payload = {
        "insight_type": request.form.get("insight_type", "").strip(),
        "insight_text": request.form.get("insight_text", "").strip(),
        "priority_score": int(request.form.get("priority_score", 5)),
    }
    try:
        r = requests.post(f"{PEOPLE_URL}/{person_id}/insights", json=payload, timeout=30)
        data = r.json()
        if r.ok:
            return render_page(people_message="Insight added.", selected_person_id=person_id)
        return render_page(people_error=data.get("detail", "Could not add insight."), selected_person_id=person_id)
    except Exception as e:
        return render_page(people_error=f"Could not reach Legacy backend: {e}", selected_person_id=person_id)


@app.route("/people/<int:person_id>/action", methods=["POST"])
def people_add_action(person_id: int):
    payload = {
        "action_text": request.form.get("action_text", "").strip(),
        "due_date": request.form.get("due_date", "").strip() or None,
    }
    try:
        r = requests.post(f"{PEOPLE_URL}/{person_id}/actions", json=payload, timeout=30)
        data = r.json()
        if r.ok:
            return render_page(people_message="Action added.", selected_person_id=person_id)
        return render_page(people_error=data.get("detail", "Could not add action."), selected_person_id=person_id)
    except Exception as e:
        return render_page(people_error=f"Could not reach Legacy backend: {e}", selected_person_id=person_id)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

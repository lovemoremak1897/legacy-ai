from waitress import serve
from chat_ui import app

serve(app, host="0.0.0.0", port=8000)
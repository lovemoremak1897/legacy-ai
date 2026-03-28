from fastapi import FastAPI
from app.ai import ask_legacy

app = FastAPI()

@app.get("/")
def home():
    return {"message": "LEGACY is online"}

@app.get("/chat")
def chat(message: str):
    reply = ask_legacy(message)
    return {"response": reply}
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import os
from pathlib import Path

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

DATABASE_URL = os.getenv("DATABASE_URL")

print("Testing PostgreSQL connection...")

try:
    engine = create_engine(DATABASE_URL)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT version();"))
        print("Connected successfully!")
        print("PostgreSQL version:", result.scalar())
except Exception as e:
    print("Connection failed:")
    print(e)
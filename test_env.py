from dotenv import load_dotenv
import os
from pathlib import Path

env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path, override=True)

print("Looking for:", env_path)
print("Exists:", env_path.exists())
print("DATABASE_URL =", os.getenv("DATABASE_URL"))
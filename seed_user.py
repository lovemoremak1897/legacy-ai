from database import SessionLocal
from models import User

db = SessionLocal()

try:
    user = User(name="Lovemore", email="lovemore@example.com")
    db.add(user)
    db.commit()
    db.refresh(user)
    print(f"User created with ID: {user.id}")
finally:
    db.close()
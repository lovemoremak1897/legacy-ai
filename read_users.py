from database import SessionLocal
from models import User

db = SessionLocal()

try:
    users = db.query(User).all()
    for user in users:
        print(user.id, user.name, user.email, user.created_at)
finally:
    db.close()
from database import SessionLocal
from models import User, Session, Message, MemoryItem, Briefing

db = SessionLocal()

try:
    print("\nUSERS")
    for user in db.query(User).all():
        print(user.id, user.name, user.email, user.created_at)

    print("\nSESSIONS")
    for session in db.query(Session).all():
        print(session.id, session.user_id, session.channel, session.started_at, session.ended_at)

    print("\nMESSAGES")
    for message in db.query(Message).all():
        print(message.id, message.session_id, message.sender, message.content, message.created_at)

    print("\nMEMORY ITEMS")
    for item in db.query(MemoryItem).all():
        print(item.id, item.user_id, item.category, item.memory_key, item.memory_value, item.importance)

    print("\nBRIEFINGS")
    for briefing in db.query(Briefing).all():
        print(briefing.id, briefing.summary, briefing.priorities, briefing.risks, briefing.opportunities)

finally:
    db.close()
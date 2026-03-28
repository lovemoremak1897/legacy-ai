from app.briefing import generate_briefing

USER_ID = "lovemore"

def run():
    briefing = generate_briefing(USER_ID)
    print("\n===== LEGACY DAILY BRIEFING =====\n")
    print(briefing)
    print("\n================================\n")

if __name__ == "__main__":
    run()
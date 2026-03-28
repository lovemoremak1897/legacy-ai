from database import engine, Base
import models  # VERY IMPORTANT (loads all tables)

print("Dropping all tables...")
Base.metadata.drop_all(bind=engine)

print("Creating all tables...")
Base.metadata.create_all(bind=engine)

print("Done.")
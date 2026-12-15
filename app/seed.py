"""Demo data: campus locations, four accounts and a handful of posts.

Runs automatically on startup when the database is empty (SEED_DEMO_DATA=true).
Reset everything from the command line with:  python -m app.seed --reset
"""
import argparse
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select

from . import ai
from .db import Base, SessionLocal, engine, init_db
from .models import Claim, Item, Location, User
from .security import hash_password

logger = logging.getLogger("campusfind.seed")

LOCATIONS = ["Library", "Cafeteria", "Sports hall", "Main entrance", "Building A", "Building B", "Building C",
             "Lecture hall A", "Campus garden", "Dormitory", "Parking lot", "Student center", "Computer lab", "Other"]

DEMO_PASSWORD = "Password123"
USERS = [
    ("leyla@campusfind.test", "Leyla Hasanova", "user"),
    ("murad@campusfind.test", "Murad Karimov", "user"),
    ("nigar@campusfind.test", "Nigar Mammadova", "user"),
    ("admin@campusfind.test", "CampusFind Admin", "admin"),
]

# (owner email, type, title, description, category, location, detail, days ago, status, secret, prompt)
ITEMS = [
    ("leyla@campusfind.test", "lost", "Black Sony headphones",
     "Over-ear Sony WH-1000XM4 headphones in black, small scratch on the left ear cup. Left them on a desk.",
     "electronics", "Library", "2nd floor, quiet zone", 3, "active", None, None),
    ("leyla@campusfind.test", "lost", "Blue metal water bottle",
     "Blue metal bottle with a university sticker and a dent near the bottom.",
     "accessories", "Sports hall", None, 2, "active", None, None),
    ("murad@campusfind.test", "found", "Black over-ear headphones",
     "Found black Sony headphones left on a desk after closing time.",
     "electronics", "Library", "2nd floor", 2, "active",
     "Small scratch on the left ear cup", "What damage or marks are on the headphones?"),
    ("murad@campusfind.test", "found", "Gray compact umbrella",
     "Compact gray umbrella left on a bench near the fountain.",
     "accessories", "Campus garden", "Bench by the fountain", 1, "active",
     "Initials M.K. written on the handle", "What is written on the handle?"),
    ("murad@campusfind.test", "found", "Set of keys on a red ring",
     "Three keys on a red ring with a tiny keychain.",
     "keys", "Main entrance", None, 20, "resolved", "Keychain has a tiny silver bell", "Describe the keychain."),
    ("murad@campusfind.test", "lost", "Student ID card",
     "My student ID card, probably dropped it while getting coffee.",
     "documents", "Cafeteria", None, 1, "active", None, None),
    ("nigar@campusfind.test", "found", "Student ID card",
     "Found a student ID card next to the coffee machine.",
     "documents", "Cafeteria", "Next to the coffee machine", 1, "active",
     "There is a sticker of a cat on the back", "What is on the back of the card?"),
    ("nigar@campusfind.test", "lost", "Silver USB-C laptop charger",
     "65W USB-C charger with a white braided cable.",
     "electronics", "Building B", "Room 204", 4, "active", None, None),
    ("nigar@campusfind.test", "lost", "Green chemistry notebook",
     "Green spiral notebook full of organic chemistry lab notes. Name on the first page.",
     "books", "Lecture hall A", None, 5, "active", None, None),
    ("nigar@campusfind.test", "found", "Blue water bottle with sticker",
     "Metal water bottle, blue, has a university sticker on it. Left near the bleachers.",
     "accessories", "Sports hall", "Near the bleachers", 1, "active",
     "Dent near the bottom", "Does the bottle have any damage? Where?"),
    ("leyla@campusfind.test", "found", "Black leather wallet",
     "Slim black leather wallet found on a table. No cash inside.",
     "accessories", "Student center", "Second floor lounge", 0, "active",
     "A photo of a dog in the front pocket", "What is in the front pocket?"),
    ("nigar@campusfind.test", "found", "White AirPods case",
     "White AirPods charging case, no earbuds inside.",
     "electronics", "Computer lab", None, 6, "active",
     "Engraved with the letter R", "Is there any engraving? What does it say?"),
]


def seed(db):
    for name in LOCATIONS:
        db.add(Location(name=name))
    users = {}
    for email, name, role in USERS:
        password = "Admin12345" if role == "admin" else DEMO_PASSWORD
        users[email] = User(email=email, name=name, role=role, password_hash=hash_password(password))
        db.add(users[email])
    db.flush()
    locs = {l.name: l for l in db.scalars(select(Location))}

    now = datetime.now(timezone.utc)
    created = []
    for i, (email, typ, title, desc, cat, loc, detail, ago, status, secret, prompt) in enumerate(ITEMS):
        when = now - timedelta(days=ago, hours=len(ITEMS) - i)
        item = Item(owner_id=users[email].id, type=typ, title=title, description=desc, category=cat,
                    location_id=locs[loc].id, location_detail=detail, date=date.today() - timedelta(days=ago),
                    status=status, secret_detail=secret, verification_prompt=prompt,
                    created_at=when, updated_at=when, resolved_at=when + timedelta(days=2) if status == "resolved" else None)
        db.add(item)
        created.append(item)
    db.flush()

    # Murad has already claimed Nigar's found ID card, so Nigar sees an incoming claim.
    id_card = next(i for i in created if i.title == "Student ID card" and i.type == "found")
    db.add(Claim(item_id=id_card.id, claimant_id=users["murad@campusfind.test"].id,
                 message="That is my student ID, I lost it at the cafeteria yesterday morning.",
                 verification_answer="A cat sticker on the back", created_at=now - timedelta(hours=5)))
    db.commit()

    # Matches are computed with the offline heuristic so seeding never spends AI quota.
    for item in created:
        if item.type == "lost":
            ai.refresh_matches(db, item, use_ai=False)
    logger.info("Seeded demo data: %d users, %d items.", len(USERS), len(created))


def seed_if_empty():
    with SessionLocal() as db:
        if db.scalar(select(Location.id).limit(1)) is None:
            seed(db)


def main():
    parser = argparse.ArgumentParser(description="Create tables and load CampusFind demo data.")
    parser.add_argument("--reset", action="store_true", help="drop every table first (deletes all data)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    if args.reset:
        Base.metadata.drop_all(engine)
    init_db()
    seed_if_empty()
    print("Done. Demo logins: leyla@campusfind.test / Password123, admin@campusfind.test / Admin12345")


if __name__ == "__main__":
    main()

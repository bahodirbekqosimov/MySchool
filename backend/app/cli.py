"""Command line tools. Usage: python -m app.cli create-admin <username> [full name]"""
import getpass
import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models.user import ROLE_ADMIN, User
from app.security import hash_password


def create_admin(username: str, full_name: str) -> None:
    """Create an admin user; the password is asked interactively (never on the command line)."""
    password = getpass.getpass("Password (min 8 chars): ")
    if len(password) < 8:
        sys.exit("Password is too short")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            sys.exit(f"User '{username}' already exists")
        db.add(User(username=username, full_name=full_name, role=ROLE_ADMIN,
                    password_hash=hash_password(password)))
        db.commit()
    print(f"Admin '{username}' created")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "create-admin":
        sys.exit(__doc__)
    create_admin(sys.argv[2], " ".join(sys.argv[3:]))

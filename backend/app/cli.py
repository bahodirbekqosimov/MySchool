"""Command line tools for accounts that cannot be made in the app.

Usage: python -m app.cli create-admin <username> [full name]
       python -m app.cli create-superadmin <username> [full name]
"""
import getpass
import sys

from sqlalchemy import select

from app.db import SessionLocal
from app.models.user import ROLE_ADMIN, ROLE_SUPERADMIN, User
from app.security import hash_password

COMMANDS = {"create-admin": ROLE_ADMIN, "create-superadmin": ROLE_SUPERADMIN}


def create_account(username: str, full_name: str, role: str) -> None:
    """Create an admin or superadmin; the password is asked interactively (never on the
    command line, so it does not stay in the shell history)."""
    password = getpass.getpass("Password (min 8 chars): ")
    if len(password) < 8:
        sys.exit("Password is too short")
    if getpass.getpass("Repeat the password: ") != password:
        sys.exit("The passwords do not match")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            sys.exit(f"User '{username}' already exists")
        db.add(User(username=username, full_name=full_name, role=role, password_hash=hash_password(password)))
        db.commit()
    print(f"{role.capitalize()} '{username}' created")


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in COMMANDS:
        sys.exit(__doc__)
    create_account(sys.argv[2], " ".join(sys.argv[3:]), COMMANDS[sys.argv[1]])

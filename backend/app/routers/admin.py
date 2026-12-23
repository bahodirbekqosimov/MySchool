"""Account management for the superadmin and admins.

The superadmin sees and manages every admin and teacher and is the only one who can
create admins or change roles. An admin sees and manages only the teachers they
created, never other admins. Mounted at /admin/users and, for the old frontend,
/admin/teachers (see app/main.py).
"""
from fastapi import APIRouter, Depends, Response
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_admin
from app.errors import AppError
from app.models.user import ROLE_ADMIN, ROLE_SUPERADMIN, ROLE_TEACHER, User
from app.schemas.auth import UserCreate, UserResponse, UserUpdate
from app.security import hash_password
from app.services.auth import revoke_all_tokens

router = APIRouter(tags=["admin"], dependencies=[Depends(require_admin)])


def managed_users(staff: User) -> Select:
    """Query of the accounts `staff` may see: everyone but superadmins for the superadmin,
    the teachers they created for an admin."""
    query = select(User).where(User.role != ROLE_SUPERADMIN)
    if staff.role != ROLE_SUPERADMIN:
        query = query.where(User.role == ROLE_TEACHER, User.created_by_id == staff.id)
    return query


def get_managed_user(db: Session, staff: User, user_id: int) -> User:
    """The account if `staff` may manage it. Others give 404, so their existence stays hidden."""
    if user_id == staff.id:
        raise AppError(400, "Change your own account on your profile (/auth/me)")
    user = db.scalar(managed_users(staff).where(User.id == user_id))
    if user is None:
        raise AppError(404, f"User {user_id} does not exist")
    return user


@router.get("", response_model=list[UserResponse])
def list_users(role: str | None = None, created_by: int | None = None,
               db: Session = Depends(get_db), staff: User = Depends(require_admin)):
    """Accounts this user manages, oldest first. The superadmin can filter with ?role=admin,
    ?role=teacher and ?created_by=<admin id> (that admin's teachers)."""
    query = managed_users(staff)
    if role:
        query = query.where(User.role == role)
    if created_by is not None and staff.role == ROLE_SUPERADMIN:
        query = query.where(User.created_by_id == created_by)
    return db.scalars(query.order_by(User.id)).all()


@router.post("", response_model=UserResponse, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db), staff: User = Depends(require_admin)):
    """Create a teacher (or, for the superadmin, an admin). 409 if the username is taken."""
    if body.role == ROLE_ADMIN and staff.role != ROLE_SUPERADMIN:
        raise AppError(403, "Only the superadmin can create admins")
    if db.scalar(select(User).where(User.username == body.username)):
        raise AppError(409, f"Username '{body.username}' is already taken")
    user = User(username=body.username, full_name=body.full_name, role=body.role,
                created_by_id=staff.id, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=UserResponse)
def update_user(user_id: int, body: UserUpdate,
                db: Session = Depends(get_db), staff: User = Depends(require_admin)):
    """Change name, reset password, block/unblock, or (superadmin only) change the role."""
    user = get_managed_user(db, staff, user_id)
    if body.role is not None and body.role != user.role:
        if staff.role != ROLE_SUPERADMIN:
            raise AppError(403, "Only the superadmin can change roles")
        user.role = body.role
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.password is not None:
        user.password_hash = hash_password(body.password)
        revoke_all_tokens(user.id)
    if body.is_active is not None:
        user.is_active = body.is_active
        if not body.is_active:
            revoke_all_tokens(user.id)
    db.commit()
    return user


@router.delete("/{user_id}", status_code=204)
def delete_user(user_id: int, db: Session = Depends(get_db), staff: User = Depends(require_admin)):
    """Delete an account and revoke its tokens. The teachers of a deleted admin stay; only
    the superadmin manages them afterwards."""
    user = get_managed_user(db, staff, user_id)
    revoke_all_tokens(user.id)
    db.delete(user)
    db.commit()
    return Response(status_code=204)

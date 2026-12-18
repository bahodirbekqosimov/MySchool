"""Admin endpoints: manage teacher accounts."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import require_admin
from app.errors import AppError
from app.models.user import User
from app.schemas.auth import TeacherCreate, TeacherResponse, TeacherUpdate
from app.security import hash_password
from app.services.auth import revoke_all_tokens

router = APIRouter(prefix="/admin/teachers", tags=["admin"], dependencies=[Depends(require_admin)])


def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise AppError(404, f"User {user_id} does not exist")
    return user


@router.get("", response_model=list[TeacherResponse])
def list_teachers(db: Session = Depends(get_db)):
    """All users, oldest first."""
    return db.scalars(select(User).order_by(User.id)).all()


@router.post("", response_model=TeacherResponse, status_code=201)
def create_teacher(body: TeacherCreate, db: Session = Depends(get_db)):
    """Create a teacher account. 409 if the username is taken."""
    if db.scalar(select(User).where(User.username == body.username)):
        raise AppError(409, f"Username '{body.username}' is already taken")
    user = User(username=body.username, full_name=body.full_name,
                password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return user


@router.patch("/{user_id}", response_model=TeacherResponse)
def update_teacher(user_id: int, body: TeacherUpdate,
                   db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Change name, reset password, or block/unblock a user."""
    user = _get_user_or_404(db, user_id)
    if body.is_active is False and user.id == admin.id:
        raise AppError(400, "You cannot block your own account")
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
def delete_teacher(user_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    """Delete a user and revoke their tokens."""
    user = _get_user_or_404(db, user_id)
    if user.id == admin.id:
        raise AppError(400, "You cannot delete your own account")
    revoke_all_tokens(user.id)
    db.delete(user)
    db.commit()
    return Response(status_code=204)

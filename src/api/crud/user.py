import os
import uuid
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.user import User
from api.schemas.user import UserCreate


async def get_user_by_id(db: AsyncSession, user_id: str) -> User | None:
    stmt = select(User).where(User.id == user_id)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    stmt = select(User).where(User.email == email)
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_user_by_login(db: AsyncSession, login: str) -> User | None:
    """Finds user by matching email or username."""
    stmt = select(User).where(or_(User.email == login, User.username == login))
    result = await db.execute(stmt)
    return result.scalar_one_or_none()


async def get_users(db: AsyncSession, skip: int = 0, limit: int = 100) -> list[User]:
    stmt = select(User).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def create_user(db: AsyncSession, user_in: UserCreate) -> User:
    from api.auth import hash_password

    user = User(
        id=user_in.id or str(uuid.uuid4()),
        email=user_in.email,
        username=user_in.username,
        hashed_password=hash_password(user_in.password),
        role=user_in.role,
        is_active=user_in.is_active,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def seed_admin_user(db: AsyncSession) -> dict:
    """Creates the default admin user from environment variables if not present."""
    from api.auth import hash_password

    admin_email = os.getenv("ADMIN_EMAIL", "admin@salesagent.com")
    admin_password = os.getenv("ADMIN_PASSWORD", "AdminSecret2026!")
    admin_username = os.getenv("ADMIN_USERNAME", "admin")

    stmt = select(User).where(or_(User.email == admin_email, User.username == admin_username))
    result = await db.execute(stmt)
    existing_admin = result.scalar_one_or_none()

    if existing_admin:
        return {
            "status": "exists",
            "message": f"Admin user already exists with email '{existing_admin.email}'",
            "user_id": existing_admin.id,
            "email": existing_admin.email,
            "role": existing_admin.role,
        }

    admin_user = User(
        id=str(uuid.uuid4()),
        email=admin_email,
        username=admin_username,
        hashed_password=hash_password(admin_password),
        role="admin",
        is_active=True,
    )
    db.add(admin_user)
    await db.commit()
    await db.refresh(admin_user)

    return {
        "status": "created",
        "message": f"Admin user created successfully with email '{admin_user.email}'",
        "user_id": admin_user.id,
        "email": admin_user.email,
        "role": admin_user.role,
    }

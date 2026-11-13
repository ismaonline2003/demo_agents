from fastapi import APIRouter, HTTPException, status
from api.db import DbDep
from api.auth import (
    verify_password,
    create_access_token,
    CurrentUserDep,
    AdminUserDep,
)
from api.schemas import (
    LoginRequest,
    TokenResponse,
    UserCreate,
    UserRead,
)
from api.crud import (
    create_user,
    get_user_by_login,
    get_users,
    seed_admin_user,
)

router = APIRouter()


@router.post("/seed", status_code=status.HTTP_201_CREATED)
async def seed_admin(db: DbDep):
    """Creates the administrator user defined in the environment variables (ADMIN_EMAIL, ADMIN_PASSWORD)."""
    return await seed_admin_user(db)


@router.post("/login", response_model=TokenResponse)
async def login(credentials: LoginRequest, db: DbDep):
    """Authenticates a user with login (email or username) and password, returning a Bearer JWT."""
    user = await get_user_by_login(db, credentials.login)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username/email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    # Generate token with user claims
    token_data = {
        "sub": user.id,
        "email": user.email,
        "username": user.username,
        "role": user.role,
    }
    access_token = create_access_token(data=token_data)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        user=UserRead.model_validate(user),
    )


@router.get("/me", response_model=UserRead)
async def get_me(current_user: CurrentUserDep):
    """Returns the authenticated user profile based on the Bearer access token."""
    return current_user


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register_user(user_in: UserCreate, db: DbDep, admin: AdminUserDep):
    """Registers a new user (admin or client). Requires Admin role."""
    existing_user = await get_user_by_login(db, user_in.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with email '{user_in.email}' already exists",
        )

    if user_in.username:
        existing_username = await get_user_by_login(db, user_in.username)
        if existing_username:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with username '{user_in.username}' already exists",
            )

    return await create_user(db, user_in)


@router.get("/users", response_model=list[UserRead])
async def list_users(db: DbDep, admin: AdminUserDep, skip: int = 0, limit: int = 100):
    """Lists all users in the system. Requires Admin role."""
    return await get_users(db, skip=skip, limit=limit)

from functools import lru_cache
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import OAuth2PasswordRequestForm
from pwdlib.exceptions import UnknownHashError
from pydantic import ValidationError
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, web_request
from app.auth.identity import email_key
from app.auth.jwt import COOKIE, create_access_token
from app.auth.limits import reserve
from app.auth.password import hash_password, verify_password
from app.core.config import settings
from app.database.session import get_db
from app.models import AuthLimit, AuthSession, User
from app.schemas.user import (
    BrowserLogin,
    PasswordChange,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def conflict():
    return HTTPException(
        409, "This address is already registered. Sign in to your existing workspace."
    )


def invalid():
    return HTTPException(
        401, "Invalid email or password", headers={"WWW-Authenticate": "Bearer"}
    )


@lru_cache(maxsize=1)
def dummy_hash():
    return hash_password(token_urlsafe(32))


def credentials_match(user, password):
    # Run a real password verification even when the address is unknown.
    try:
        valid = verify_password(password, user.password_hash if user else dummy_hash())
    except (UnknownHashError, ValueError):
        return False
    return user is not None and valid


def profile(db, user):
    result = UserResponse.model_validate(user)
    result.case_conflict = (
        db.scalar(
            select(User.id)
            .where(User.email_key == user.email_key, User.id != user.id)
            .limit(1)
        )
        is not None
    )
    return result


@router.post("/register", response_model=UserResponse, status_code=201)
def register_user(
    user_data: UserCreate, request: Request, db: Session = Depends(get_db)
):
    key = email_key(user_data.email)
    reserve(db, request, key, "signup")
    if db.scalar(select(User.id).where(User.email_key == key).limit(1)) is not None:
        raise conflict()
    user = User(
        email=user_data.email,
        password_hash=hash_password(user_data.password.get_secret_value()),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.scalar(select(User.id).where(User.email_key == key).limit(1)) is not None:
            raise conflict() from None
        raise
    return user


def authenticate(db, request, data, *, browser=False):
    key = email_key(data.email)
    bucket = reserve(db, request, key)
    rows = db.scalars(select(User).where(User.email_key == key).limit(2)).all()
    if len(rows) > 1:
        # Never choose between legacy accounts by password, creation date or data size.
        user = db.scalar(
            select(User).where(User.email_key == key, User.email == data.email)
        )
    else:
        user = rows[0] if rows else None
    if not credentials_match(user, data.password.get_secret_value()):
        raise invalid()
    # Reject a newly issued session if another request changed the password
    # during verification. Serialize issuance against password changes.
    current = db.scalar(
        select(User.password_hash).where(User.id == user.id).with_for_update()
    )
    if current != user.password_hash:
        raise invalid()
    db.execute(delete(AuthLimit).where(AuthLimit.bucket == bucket))
    token = create_access_token(
        db, user.id, browser=browser, remember=browser and data.remember
    )
    result = profile(db, user) if browser else None
    db.commit()
    return token, result


@router.post("/login", response_model=TokenResponse)
def login_user(user_data: UserLogin, request: Request, db: Session = Depends(get_db)):
    token, _ = authenticate(db, request, user_data)
    return TokenResponse(access_token=token, token_type="bearer")


@router.post("/token", response_model=TokenResponse)
def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    try:
        data = UserLogin(email=form_data.username, password=form_data.password)
    except ValidationError:
        raise invalid() from None
    return login_user(data, request, db)


@router.post(
    "/session", response_model=UserResponse, dependencies=[Depends(web_request)]
)
def open_session(
    data: BrowserLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    token, user = authenticate(db, request, data, browser=True)
    response.set_cookie(
        COOKIE,
        token,
        httponly=True,
        samesite="strict",
        path="/api/v1",
        secure=request.url.scheme == "https" or not settings.local_mode,
        max_age=7 * 86400 if data.remember else None,
    )
    return user


@router.get("/me", response_model=UserResponse)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return profile(db, user)


def drop_cookie(request, response):
    if request.state.browser:
        response.delete_cookie(COOKIE, path="/api/v1", httponly=True, samesite="strict")


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user.id, AuthSession.id == request.state.session_id
        )
    )
    db.commit()
    drop_cookie(request, response)


@router.post("/password", status_code=204)
def change_password(
    data: PasswordChange,
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    uid, key = user.id, user.email_key
    bucket = reserve(db, request, key, "change")
    user = db.scalar(
        select(User)
        .where(User.id == uid)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    old = data.current_password.get_secret_value()
    new = data.new_password.get_secret_value()
    if not credentials_match(user, old):
        raise HTTPException(400, "The current password is incorrect.")
    if not new.strip() or new == old:
        raise HTTPException(
            422, "Choose a different password of at least 15 characters."
        )
    user.password_hash = hash_password(new)
    db.execute(delete(AuthSession).where(AuthSession.user_id == uid))
    db.execute(delete(AuthLimit).where(AuthLimit.bucket == bucket))
    db.commit()
    drop_cookie(request, response)

from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.jwt import COOKIE, decode_access_token
from app.database.base import utc_now_naive
from app.database.session import get_db
from app.models.auth import AuthSession
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)


def web_request(request: Request):
    # Cookie requests require a non-simple header. Only allowlisted browser
    # origins can send it cross-origin, even from other localhost ports.
    if request.headers.get("X-Aura-Web") != "1":
        raise HTTPException(403, "Open AURA in the same browser and retry.")


def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        401, "Sign in to continue.", headers={"WWW-Authenticate": "Bearer"}
    )
    browser = "authorization" not in request.headers
    if browser:
        token = request.cookies.get(COOKIE)
        if token:
            web_request(request)
    if not token:
        raise unauthorized
    try:
        payload = decode_access_token(token, browser=browser)
        uid = int(payload["sub"])
        if not 0 < uid <= 2147483647:
            raise unauthorized
    except (JWTError, ValueError, TypeError, KeyError, OverflowError):
        raise unauthorized from None
    user = db.scalar(
        select(User)
        .join(AuthSession)
        .where(
            User.id == uid,
            AuthSession.id == payload["jti"],
            AuthSession.expires_at > utc_now_naive(),
        )
    )
    if user is None:
        raise unauthorized
    # A second tab may have replaced the shared browser cookie while this
    # tab still displays the previous user's workspace.
    if (
        browser
        and request.url.path != "/api/v1/auth/me"
        and request.headers.get("X-Aura-Account") != str(uid)
    ):
        raise unauthorized
    request.state.session_id = payload["jti"]
    request.state.browser = browser
    return user

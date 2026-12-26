"""Shared dependencies for the API: service deps and ops-console authentication."""

import hmac
from functools import lru_cache

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import get_settings
from app.conversations import Deps
from app.llm import get_provider
from app.phrasing import get_completer
from app.tms import get_tms

SESSION_COOKIE = "ndr_session"
SESSION_MAX_AGE_S = 12 * 3600


@lru_cache
def get_deps() -> Deps:
    settings = get_settings()
    llm = get_provider(settings)
    return Deps(tms=get_tms(), llm=llm, settings=settings, phraser=get_completer(settings, llm))


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_settings().session_secret, salt="ops-session")


def check_credentials(username: str, password: str) -> bool:
    for pair in get_settings().ops_users.split(","):
        user, _, pw = pair.strip().partition(":")
        if user and hmac.compare_digest(user, username) and hmac.compare_digest(pw, password):
            return True
    return False


def make_session_token(username: str) -> str:
    return _serializer().dumps({"u": username})


def require_user(request: Request) -> str:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(401, "login required")
    try:
        data = _serializer().loads(token, max_age=SESSION_MAX_AGE_S)
    except (BadSignature, SignatureExpired) as e:
        raise HTTPException(401, "session expired") from e
    return str(data["u"])

from collections.abc import AsyncIterator
from typing import Annotated
import secrets

from fastapi import Depends
from fastapi.security import APIKeyHeader, HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import decode_access_token
from app.core.errors import NotFoundError, PermissionDeniedError, AuthenticationError
from app.db.session import get_session
from app.schemas.types import AccountNumber
from app.db.models import Account
from app.services import account_service

_bearer = HTTPBearer(auto_error=False)
_admin_key_header = APIKeyHeader(name="X-Admin-Key", auto_error=False)

async def require_admin_key(admin_key: Annotated[str | None, Depends(_admin_key_header)]) -> None:
    expected = settings.admin_api_key.get_secret_value().encode("utf-8")
    if admin_key is None or not secrets.compare_digest(
        admin_key.encode("utf-8"), expected
    ):
        raise PermissionDeniedError("Admin access required")

async def get_db_session() -> AsyncIterator[AsyncSession]:
    async for session in get_session():
        yield session

SessionDep = Annotated[AsyncSession, Depends(get_db_session)]

async def get_current_account(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)], session: SessionDep) -> Account:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Not authenticated")
    account_number = decode_access_token(credentials.credentials)
    try:
        return await account_service.get_account(session, account_number)
    except NotFoundError as exc:
        raise AuthenticationError("Invalid token") from exc

def require_account_owner(account_number: AccountNumber, current_account: Annotated[Account, Depends(get_current_account)]) -> Account:
    if current_account.account_number != account_number:
        raise PermissionDeniedError("You do not own this account")
    return current_account
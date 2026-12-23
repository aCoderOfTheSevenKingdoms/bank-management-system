from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import AccountClosedError, AuthenticationError
from app.core.security import create_access_token, hash_pin, verify_pin
from app.db.models import Account
from app.enums import AccountStatus
from app.schemas.auth import LoginRequest, PinReset, TokenResponse

# Precomputed once at module load so missing-account checks take similar time
_DUMMY_HASH = hash_pin("000000")

async def authenticate(session: AsyncSession, payload: LoginRequest) -> TokenResponse:
    stmt = select(Account).where(Account.account_number == payload.account_number)
    account = (await session.execute(stmt)).scalar_one_or_none()

    hash_to_check = account.pin_hash if account is not None else _DUMMY_HASH
    is_valid = verify_pin(payload.pin, hash_to_check)

    if account is None or not is_valid or account.status == AccountStatus.CLOSED:
        raise AuthenticationError("Invalid account number or PIN")

    token = create_access_token(payload.account_number, timedelta(minutes=settings.access_token_expire_minutes))

    response = TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=settings.access_token_expire_minutes * 60
    )

    return response

async def reset_pin(session: AsyncSession, account_number: str, payload: PinReset):
    # 1. Lock the account row for the duration of the reset transaction
    stmt = (
        select(Account)
        .where(Account.account_number == account_number)
        .with_for_update(of=Account)
    )
    account = (await session.execute(stmt)).scalar_one_or_none()
    
    hash_to_check = account.pin_hash if account is not None else _DUMMY_HASH
    is_valid = verify_pin(payload.old_pin, hash_to_check)

    if account is None or not is_valid:
        raise AuthenticationError("Invalid account number or PIN")

    if account.status == AccountStatus.CLOSED:
        raise AccountClosedError("Closed account cannot reset PIN")

    # 2. Hash the new PIN and persist
    account.pin_hash = hash_pin(payload.new_pin)

    await session.flush()
    await session.commit()

    
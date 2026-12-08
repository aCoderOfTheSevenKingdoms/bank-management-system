from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError

from app.core.errors import ConflictError, NotFoundError
from app.core.security import hash_pin
from app.enums import AccountStatus
from app.schemas.account import AccountCreate, AccountUpdate
from app.db.models import Account, Customer
from app.services.account_number import generate_account_number

MAX_NUMBER_ATTEMPTS = 5

async def get_account(session: AsyncSession, account_number: str, *, lock: bool = False) -> Account:
    stmt = (
        select(Account)
        .options(selectinload(Account.customer))
        .where(Account.account_number == account_number)
    )
    if lock:
        stmt = stmt.with_for_update()
    account = (await session.execute(stmt)).scalar_one_or_none()
    if account is None:
        raise NotFoundError("Account not found")    
    return account

async def create_account(session: AsyncSession, data: AccountCreate) -> Account:
    pin_hash = hash_pin(data.pin)

    for _ in range(MAX_NUMBER_ATTEMPTS):
        customer = Customer(name=data.name, email=data.email, date_of_birth=data.date_of_birth)
        account = Account(
            account_number=generate_account_number(),
            customer=customer,
            pin_hash=pin_hash,
        )
        try:
            async with session.begin_nested(): # savepoint: a failed attempt doesn't posion the session
                session.add_all([customer, account])
                await session.flush()
        except IntegrityError as exc:
            if "email" in str(exc.orig).lower(): # relies on constraint name uq_customers_email
                raise ConflictError("An account with this email already exists") from exc
            continue # account_number collision -> try a new number
        await session.commit()
        return await get_account(session, account.account_number)
    raise RuntimeError("Could not generate a unique account number") # caught by the 500 handler

async def list_accounts(
    session: AsyncSession, *, status: AccountStatus | None, limit: int, offset: int
) -> tuple[list[Account], int]:
    filters = [Account.status == status] if status else []

    total = await session.scalar(select(func.count()).select_from(Account).where(*filters))
    result = await session.scalars(
        select(Account)
        .options(selectinload(Account.customer))
        .where(*filters)
        .order_by(Account.created_at.desc(), Account.id)
        .limit(limit)
        .offset(offset) 
    ) 
    return list(result.all()), total or 0

async def update_account(session: AsyncSession, account_number: str, data: AccountUpdate) -> Account:
    account = await get_account(session, account_number)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(account.customer, field, value)
    try: 
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("An account with this email already exists") from exc
    await session.refresh(account.customer) # pick up the new updated_at
    return account

async def close_account(session: AsyncSession, account_number: str) -> None:
    account = await get_account(session, account_number, lock=True) # FOR UPDATE
    if account.status == AccountStatus.CLOSED:
        raise ConflictError("Account is already closed")
    if account.balance != 0:
        raise ConflictError("Balance must be zero before closing the account") 
    account.status = AccountStatus.CLOSED # soft delete
    await session.commit()
    
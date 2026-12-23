from typing import Annotated

from fastapi import APIRouter, Query, Depends

from app.api.deps import SessionDep, require_account_owner, require_admin_key
from app.enums import AccountStatus
from app.schemas.account import AccountCreate, AccountRead, AccountUpdate
from app.schemas.types import AccountNumber
from app.services import account_service
from app.api.deps import require_admin_key
from app.schemas.common import Page, PaginationParams

router = APIRouter(prefix="/accounts", tags=["accounts"])

@router.post("", response_model=AccountRead, status_code=201) 
async def create_account(payload: AccountCreate, session: SessionDep):
    return await account_service.create_account(session, payload)

@router.get("", response_model=Page[AccountRead], dependencies=[Depends(require_admin_key)])
async def list_accounts(
    session: SessionDep,
    pagination: Annotated[PaginationParams, Query()],
    status: AccountStatus | None = None,
):
    accounts, total = await account_service.list_accounts(
        session, status = status, limit = pagination.limit, offset=pagination.offset
    )
    return Page[AccountRead](
        items=[AccountRead.model_validate(a) for a in accounts],
        total=total,
        limit=pagination.limit,
        offset=pagination.offset,
    )

@router.get("/{account_number}", response_model=AccountRead, dependencies=[Depends(require_account_owner)])
async def get_account(account_number: AccountNumber, session: SessionDep):
    return await account_service.get_account(session, account_number)

@router.patch("/{account_number}", response_model=AccountRead, dependencies=[Depends(require_account_owner)])
async def update_account(account_number: AccountNumber, payload: AccountUpdate, session: SessionDep):
    return await account_service.update_account(session, account_number, payload)

@router.delete("/{account_number}", status_code=204, dependencies=[Depends(require_account_owner)])
async def close_account(account_number: AccountNumber, session: SessionDep):
    await account_service.close_account(session, account_number)
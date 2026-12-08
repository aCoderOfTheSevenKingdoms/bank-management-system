from fastapi import APIRouter

from app.api.deps import SessionDep
from app.schemas.account import AccountCreate, AccountRead
from app.services import account_service

router = APIRouter(prefix="/accounts", tags=["accounts"])

@router.post("", response_model=AccountRead, status_code=201) 
async def create_account(payload: AccountCreate, session: SessionDep):
    return await account_service.create_account(session, payload)


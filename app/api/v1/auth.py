from typing import Annotated

from fastapi import APIRouter, Depends, Path, status
from fastapi.responses import JSONResponse

from app.api.deps import SessionDep, require_account_owner
from app.schemas.auth import LoginRequest, PinReset, TokenResponse
from app.schemas.types import AccountNumber
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=TokenResponse, status_code=status.HTTP_200_OK)
async def login(payload: LoginRequest, session: SessionDep) -> TokenResponse:
    return await auth_service.authenticate(session, payload)

@router.put("/{account_number}/pin", dependencies=[Depends(require_account_owner)])
async def reset_pin(session: SessionDep, account_number: Annotated[AccountNumber, Path(description="10-digit account number")], payload: PinReset):
    await auth_service.reset_pin(session, account_number, payload)
    return JSONResponse(
        content="Pin reset successful",
        status_code=status.HTTP_204_NO_CONTENT
    )    
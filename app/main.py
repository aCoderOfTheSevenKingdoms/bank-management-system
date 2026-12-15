from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.error_handlers import register_exception_handlers
from app.core.config import settings
from app.core.logging import setup_logging
from app.core.middleware import RequestIDMiddleware
from app.db.session import get_session

from app.api.v1.router import api_router

setup_logging(settings)
app = FastAPI(title="Bank API", version="0.1.0")
app.add_middleware(RequestIDMiddleware)
register_exception_handlers(app)

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/health/ready")
async def ready(session: AsyncSession = Depends(get_session)):
    await session.execute(text("SELECT 1"))
    return {"status": "ready"}

app.include_router(api_router)
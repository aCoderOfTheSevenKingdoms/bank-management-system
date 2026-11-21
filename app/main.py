from fastapi import Depends, FastAPI
from sqlalchemy import text 
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session

app = FastAPI(title="Bank API", version="0.1.0")

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/health/ready")
async def ready(session: AsyncSession = Depends(get_session)):
    await session.execute(text("SELECT 1"))
    return {"status": "ready"}
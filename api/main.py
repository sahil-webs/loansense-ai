"""The LoanSense API. Run: python -m uvicorn api.main:app"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from api import applications, auth, db, policy, risk_demo


@asynccontextmanager
async def lifespan(app):
    db.upgrade()
    yield


app = FastAPI(title="LoanSense AI", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(applications.router)
app.include_router(policy.router)
app.include_router(risk_demo.router)


@app.get("/health")
def health():
    with db.transaction() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok"}

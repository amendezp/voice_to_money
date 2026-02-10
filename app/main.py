import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import health, webhook
from app.services.supabase_client import init_supabase

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_supabase()
    yield


app = FastAPI(
    title="Voice to Money",
    description="WhatsApp chatbot for micro-loan applications via voice notes",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health.router, tags=["health"])
app.include_router(webhook.router, prefix="/api", tags=["webhook"])

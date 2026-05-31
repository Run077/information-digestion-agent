from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.health import router as health_router
from app.models.base import create_all_tables


@asynccontextmanager
async def lifespan(_: FastAPI):
    create_all_tables()
    yield


app = FastAPI(title="Information Digestion Agent", lifespan=lifespan)
app.include_router(health_router)

from fastapi import FastAPI
from backend.api.health import router as health_router
from backend.api.dependencies import lifespan
from backend.api.documents import router as documents_router
from backend.api.query import router as query_router

from fastapi.middleware.cors import CORSMiddleware

from backend.config import CORS_ORIGINS

app = FastAPI(
    title="AI Document Assistant",
    description="AI Document Assistant API",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(health_router)
app.include_router(documents_router)
app.include_router(query_router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
    expose_headers=["Content-Disposition"],
)
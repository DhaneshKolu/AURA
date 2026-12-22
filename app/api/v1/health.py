from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.database.session import engine
from app.services.embedding_service import EmbeddingService


router = APIRouter(
    tags=["Health"],
)


@router.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }


@router.get("/health/encoder")
def encoder_health():
    """Report this API process only. Reading status never starts a load."""
    return {"warmup_enabled": settings.EMBEDDING_WARMUP, **EmbeddingService.status()}


@router.get("/health/ready")
def readiness_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "ready",
            "database": "connected",
        }

    except SQLAlchemyError:
        return {
            "status": "not_ready",
            "database": "disconnected",
        }
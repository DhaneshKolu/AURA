from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.insights import router as insights_router

from app.auth.router import router as auth_router

from app.users.router import router as users_router


from app.documents.router import router as documents_router

from app.chat.router import router as chat_router

from app.chat.conversation_router import (
    router as conversation_router
)

from app.goals.router import router as goals_router
from app.memory.router import router as memory_router


router = APIRouter()


# Health
router.include_router(
    health_router
)


# Authentication
router.include_router(
    auth_router
)


# Users
router.include_router(
    users_router
)


# The Celery demo routes accept arbitrary task IDs and have no ownership
# data. Keep them out of the application API.


# Documents
router.include_router(
    documents_router
)


# Chat
router.include_router(
    chat_router
)


# Conversations
router.include_router(
    conversation_router
)


# Memory
router.include_router(
    memory_router
)
router.include_router(goals_router)
router.include_router(insights_router)

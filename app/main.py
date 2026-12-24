from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import router as api_router
from app.core.config import settings
from app.services.embedding_service import EmbeddingService


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.EMBEDDING_WARMUP:
        EmbeddingService.start_warmup()
    yield


app = FastAPI(
    lifespan=lifespan,
    title=settings.APP_NAME,
    debug=False,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]
    if settings.local_mode
    else [],
    allow_credentials=True,
    expose_headers=["Retry-After"],
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(
    api_router,
    prefix="/api/v1",
)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    if request.url.path.startswith("/api/v1/auth/"):
        # FastAPI normally includes rejected input values in field errors.
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Check the email address and password length. New passwords must be 15 to 128 characters."
            },
        )
    return await request_validation_exception_handler(request, exc)


@app.middleware("http")
async def private_responses(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.headers import SecurityHeaders
from app.core.rate_limit import limiter
from app.dependencies.database import DbSession
from app.frontend import add_frontend
from app.routers import (
    admin,
    auth,
    bookings,
    complaints,
    conversations,
    customers,
    notifications,
    payments,
    photos,
    providers,
    services,
    ws,
)

app = FastAPI(
    title="Sewa Home API",
    description="Home service marketplace for Kathmandu Valley.",
    version="0.6.0",
    # Upload routes set their own, larger limit.
    max_body_size=1024 * 1024,
)
app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)
# Added last, so it is outermost and no other middleware answers without these headers.
app.add_middleware(SecurityHeaders)


@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=headers)


@app.exception_handler(RateLimitExceeded)
def handle_rate_limit(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        {"detail": "Too many attempts. Please wait a minute and try again"},
        status_code=429,
        headers={"Retry-After": "60"},
    )


api = APIRouter(prefix="/api/v1")


@api.get("/health", tags=["Health"])
def health(db: DbSession) -> dict[str, str]:
    """Check that the API is up and can reach the database."""
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


for module in (
    auth,
    customers,
    services,
    providers,
    bookings,
    complaints,
    payments,
    conversations,
    notifications,
    photos,
    admin,
    ws,
):
    api.include_router(module.router)
app.include_router(api)

# Last, so that it only answers what no API route does.
if frontend_dir := get_settings().frontend_dir:
    add_frontend(app, frontend_dir)

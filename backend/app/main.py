"""FastAPI application: API routes, security middleware, and the built React app."""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from .config import get_settings
from .database import Base, SessionLocal, engine
from .models import Company, User
from .routers import auth, company, customers, dashboard, gstin, invoices, numbering, products, sms, users
from .security import hash_password

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("textiles")
settings = get_settings()

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
    "connect-src 'self'; font-src 'self' data:; object-src 'none'; frame-ancestors 'none'; "
    "base-uri 'self'; form-action 'self'"
)


def seed() -> None:
    """Create tables, the company row and the first admin account."""
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Company.id).limit(1)) is None:
            db.add(Company())
        if db.scalar(select(User.id).limit(1)) is None:
            if not settings.admin_password:
                if settings.is_production:
                    raise RuntimeError("Set ADMIN_PASSWORD to create the first admin account.")
                settings.admin_password = "admin12345"
                log.warning("ADMIN_PASSWORD not set; created admin with the development password 'admin12345'.")
            if len(settings.admin_password) < 8:
                raise RuntimeError("ADMIN_PASSWORD must be at least 8 characters.")
            db.add(User(username=settings.admin_username, full_name="Administrator", role="admin",
                        hashed_password=hash_password(settings.admin_password)))
            log.info("Created admin user '%s'", settings.admin_username)
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed()
    yield


app = FastAPI(
    title="Textiles Billing API",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/api/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/api/openapi.json",
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-Requested-With"],
    )


@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # CSRF defence: browsers will not send a custom header cross-site without a CORS preflight,
    # which we only allow for configured origins. A forged form post therefore never carries it.
    if request.method in UNSAFE_METHODS and request.url.path.startswith("/api/"):
        if request.headers.get("x-requested-with") != "XMLHttpRequest":
            return JSONResponse({"detail": "Missing X-Requested-With header"}, status_code=403)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = CSP
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health")
def health():
    return {"status": "ok"}


for r in (auth, users, company, customers, products, invoices, dashboard, numbering, gstin):
    app.include_router(r.router)
app.include_router(gstin.key_router)
app.include_router(sms.settings_router)
app.include_router(sms.router)


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def api_not_found(path: str):
    return JSONResponse({"detail": "Not found"}, status_code=404)


# Serve the built React app (production Docker image) from the same origin as the API.
_static = Path(settings.static_dir) if settings.static_dir else None
if _static and (_static / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=_static / "assets"), name="assets")
    _root = _static.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        candidate = (_static / path).resolve()
        # Only serve real files inside the build folder; everything else is a client-side route.
        if path and candidate.is_file() and candidate.is_relative_to(_root):
            return FileResponse(candidate)
        return FileResponse(_static / "index.html")

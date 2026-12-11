import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from database.migrations import migrate

from .config import API, ON_RENDER, ROOT, check_configuration
from .database import SessionLocal, begin_write
from .middleware.http import RequestProtection
from .routers import admin, auth, community, donations, notifications, people, workflow
from .services.donations import expiry_scan

logger = logging.getLogger("foodbridge")
FRONTEND = ROOT / "frontend"

def expire():
    with SessionLocal() as db:
        begin_write(db)
        expiry_scan(db)
        db.commit()

async def monitor():
    while True:
        try:
            await run_in_threadpool(expire)
        except SQLAlchemyError:
            logger.exception("The scheduled expiry scan failed.")
        await asyncio.sleep(30)

@asynccontextmanager
async def lifespan(app):
    check_configuration()
    migrate()
    if ON_RENDER:
        from .services.render_startup import initialize

        initialize()
    task = asyncio.create_task(monitor())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

app = FastAPI(title="Food Bridge API", version="1.0.0", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(RequestProtection)

@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(str(part) for part in entry["loc"] if part != "body"),
               "message": entry["msg"]} for entry in exc.errors()]
    return JSONResponse({"detail": "Check the highlighted input.", "errors": errors}, status_code=422)

@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logger.error("Database operation failed: %s", type(exc).__name__)
    busy = isinstance(exc, OperationalError)
    return JSONResponse({"detail": "The database is temporarily unavailable. Try again."},
                        status_code=503 if busy else 500)

for group in (auth, people, donations, workflow, community, notifications, admin):
    app.include_router(group.router, prefix=API)

for folder in ("assets", "css", "js", "translations", "vendor"):
    app.mount("/" + folder, StaticFiles(directory=FRONTEND / folder, check_dir=False), name=folder)

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(FRONTEND / "index.html")

@app.get("/docs", include_in_schema=False)
def docs():
    return HTMLResponse("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Food Bridge API</title><link rel="stylesheet" href="/vendor/swagger-ui.css"></head>
<body><div id="swagger-ui"></div><script src="/vendor/swagger-ui-bundle.js"></script>
<script src="/js/swagger.js"></script></body></html>""")

@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return FileResponse(FRONTEND / "assets" / "foodbridge.png", media_type="image/png")

@app.get("/{unknown:path}", include_in_schema=False)
def unknown_route(unknown: str):
    if unknown == "api" or unknown.startswith("api/"):
        return JSONResponse({"detail": "API endpoint was not found."}, status_code=404)
    return FileResponse(FRONTEND / "index.html", status_code=404)

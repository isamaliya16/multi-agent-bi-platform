import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text, update
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException

from app.api import auth, files, monitoring, studio, workflows
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.database.db import new_session
from app.database.models import EvaluationRun
from app.services.common import seed_reference_data

log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    if len(get_settings().jwt_secret) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 characters")
    with new_session() as db:
        seed_reference_data(db)
        # evaluations run inside this process, so any still "running" were cut off by a restart
        db.execute(update(EvaluationRun).where(EvaluationRun.status == "running")
                   .values(status="failed", summary={"error": "Interrupted by a server restart"}))
        db.commit()
    yield


def error(status: int, message: str, details=None) -> JSONResponse:
    return JSONResponse({"error": {"status": status, "message": message, "details": details}}, status)


def create_app() -> FastAPI:
    app = FastAPI(title="Multi-Agent BI Platform", version="1.0.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origins.split(","),
                       allow_methods=["*"], allow_headers=["Authorization", "Content-Type"],
                       expose_headers=["Content-Disposition"])

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return error(exc.status_code, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        # never echo the submitted values back: they may contain passwords
        details = [{"field": ".".join(map(str, e["loc"][1:])), "message": e["msg"]} for e in exc.errors()]
        return error(422, "Invalid input", jsonable_encoder(details))

    @app.exception_handler(IntegrityError)
    async def conflict(_: Request, exc: IntegrityError):
        log.warning("write conflict", exc_info=exc)
        return error(409, "That conflicts with something that already exists")

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception):
        log.error("unhandled error", exc_info=exc, extra={"path": request.url.path})
        return error(500, "Internal error")

    @app.get("/health", tags=["health"])
    def health():
        try:
            with new_session() as db:
                db.execute(text("select 1"))
        except Exception:
            return error(503, "Database unavailable")
        return {"data": {"status": "ok"}}

    for module in (auth, files, workflows, studio, monitoring):
        app.include_router(module.router, prefix="/api")
    return app

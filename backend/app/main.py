import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import PurePath

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import accounts, administration, board, claims, experiments, lifecycle, live, reports
from .config import Settings
from .database import connect, database_revision
from .security import Db

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' blob:; font-src 'self'; connect-src 'self' ws: wss:; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
WRITE_METHODS = {"POST", "PATCH", "DELETE", "PUT"}
logger = logging.getLogger("uvicorn.error")


class WebFiles(StaticFiles):
    async def get_response(self, path, scope):
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            route = PurePath(path)
            if (error.status_code != 404 or not route.parts or route.suffix
                    or route.parts[0] in {"api", "assets", "photos", "art"}
                    or "text/html" not in Headers(scope=scope).get("accept", "")):
                raise
            response = await super().get_response("index.html", scope)
        if response.headers.get("content-type", "").startswith("text/html"):
            response.headers["Content-Security-Policy"] = CSP
            response.headers["Cache-Control"] = "no-cache"
        return response


def create_app(settings: Settings | None = None):
    settings = settings or Settings.load()
    dialect = settings.database_url.get_backend_name()

    def check_schema(engine):
        try:
            current, expected = database_revision(engine)
        except SQLAlchemyError:
            return "数据库暂时不可用，请检查服务配置", ()
        if current != expected:
            return "数据库结构未就绪。请先运行 python manage.py 执行迁移", current
        return "", current

    @asynccontextmanager
    async def lifespan(app):
        engine = connect(settings)
        try:
            app.state.engine = engine
            app.state.schema_issue, revision = check_schema(engine)
            logger.info("Database driver=%s demo=%s schema=%s", dialect, settings.demo, ",".join(revision) or "unavailable")
            yield
        finally:
            engine.dispose()

    desktop = bool(settings.desktop_key)
    app = FastAPI(title="校园失物招领 API", version="2.0.6-preview.3", lifespan=lifespan,
                  docs_url=None if desktop else "/docs", redoc_url=None,
                  openapi_url=None if desktop else "/openapi.json")
    app.state.settings = settings
    app.add_middleware(GZipMiddleware, minimum_size=1024)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if desktop and not hmac.compare_digest(request.headers.get("x-campus-desktop", "").encode(),
                                               settings.desktop_key.encode()):
            return JSONResponse({"detail": "请从桌面应用打开"}, status_code=403)
        if request.url.path.startswith("/api/") and request.url.path != "/api/health" and app.state.schema_issue:
            return JSONResponse({"detail": app.state.schema_issue}, status_code=503)
        if request.method in WRITE_METHODS:
            expected_origin = f"{request.url.scheme}://{request.headers.get('host', '')}"
            origin = request.headers.get("origin")
            if request.headers.get("sec-fetch-site") == "cross-site" or (origin and origin != expected_origin and not (
                not desktop and origin == "http://127.0.0.1:5173" and expected_origin == "http://127.0.0.1:8000"
            )):
                return JSONResponse({"detail": "请求来源无效"}, status_code=403)
            if request.headers.get("content-length", "").isdigit() and int(request.headers["content-length"]) > 4 * 1024 * 1024:
                return JSONResponse({"detail": "上传内容太大"}, status_code=413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "private, no-store"
        if request.url.path == "/" or request.url.path.endswith(".html"):
            response.headers["Content-Security-Policy"] = CSP
        return response

    if desktop:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "请检查输入格式、必填项及长度"}, status_code=422)

    @app.exception_handler(OperationalError)
    async def database_error(request, exc):
        return JSONResponse({"detail": "数据库暂时不可用，请稍后重试"}, status_code=503)

    @app.get("/api/health")
    def health(db: Db):
        if app.state.schema_issue:
            app.state.schema_issue, _ = check_schema(app.state.engine)
            if app.state.schema_issue:
                return JSONResponse({"detail": app.state.schema_issue, "database": dialect}, status_code=503)
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": db.bind.dialect.name, "demo": settings.demo}

    for router in (accounts.router, board.router, claims.router, lifecycle.router, reports.router,
                   administration.router, experiments.router, live.router):
        app.include_router(router)
    if (settings.frontend_dir / "index.html").is_file():
        files = WebFiles if settings.web_history and not desktop else StaticFiles
        app.mount("/", files(directory=settings.frontend_dir, html=True), name="frontend")
    return app


app = create_app()

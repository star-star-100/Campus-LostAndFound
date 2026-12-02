import hmac
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import accounts, board, claims
from .config import Settings
from .database import connect, migrate
from .security import Db
from .seed import seed

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' blob:; font-src 'self'; connect-src 'self'; "
       "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
WRITE_METHODS = {"POST", "PATCH", "DELETE", "PUT"}


def create_app(settings: Settings | None = None):
    settings = settings or Settings.load()

    @asynccontextmanager
    async def lifespan(app):
        engine = connect(settings)
        try:
            migrate(engine)
            seed(engine, settings)
            app.state.engine = engine
            yield
        finally:
            engine.dispose()

    desktop = bool(settings.desktop_key)
    app = FastAPI(title="校园失物招领 API", version="1.0.0", lifespan=lifespan,
                  docs_url=None if desktop else "/docs", redoc_url=None,
                  openapi_url=None if desktop else "/openapi.json")
    app.state.settings = settings

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if desktop and not hmac.compare_digest(request.headers.get("x-campus-desktop", "").encode(),
                                               settings.desktop_key.encode()):
            return JSONResponse({"detail": "请从桌面应用打开"}, status_code=403)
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
        db.execute(text("SELECT 1"))
        return {"status": "ok", "database": db.bind.dialect.name, "demo": settings.demo}

    for router in (accounts.router, board.router, claims.router):
        app.include_router(router)
    if (settings.frontend_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app


app = create_app()

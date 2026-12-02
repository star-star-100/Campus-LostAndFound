"""Development or shared-service host: python -m uvicorn app.main:app"""
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from .api import Api
from .store import Database, Problem


@asynccontextmanager
async def lifespan(app):
    app.state.api = Api(Database())
    yield


app = FastAPI(title="Campus Lost & Found", version="0.2", lifespan=lifespan)


@app.api_route("/api/{route:path}", methods=["GET", "POST"])
async def endpoint(route: str, request: Request):
    try:
        body = {}
        if request.method == "POST":
            if request.headers.get("content-type","").split(";")[0] != "application/json":
                raise Problem(415,"请发送 JSON")
            try:
                body = await request.json()
            except ValueError:
                raise Problem(400,"JSON 格式有误")
            if not isinstance(body,dict): raise Problem(400,"需要 JSON 对象")
        token = request.headers.get("authorization","").removeprefix("Bearer ")
        return await run_in_threadpool(app.state.api.handle,request.method,"/api/"+route,token,body)
    except Problem as exc:
        return JSONResponse({"detail":str(exc)},status_code=exc.status)

"""LiteQuery FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from litequery import __version__
from litequery.api import auth as auth_api
from litequery.api import chat as chat_api
from litequery.api import datasources as ds_api
from litequery.api import eval as eval_api
from litequery.api import semantic as semantic_api
from litequery.api import settings as settings_api
from litequery.api import sql as sql_api
from litequery.config import get_settings
from litequery.core.sqlgate import SQLGateError
from litequery.db.init_db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    if get_settings().seed_demo:
        try:
            from litequery.seed.demo import seed_demo
            seed_demo()
        except Exception as e:  # never let demo seeding block startup
            print(f"[litequery] demo seed skipped: {e}")
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="LiteQuery",
        version=__version__,
        description="轻量 Text2SQL Agent 应用",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_list() or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # exception handlers
    @app.exception_handler(SQLGateError)
    async def _sqlgate(_req: Request, exc: SQLGateError):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(ValueError)
    async def _valueerr(_req: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    # routers
    app.include_router(auth_api.router)
    app.include_router(ds_api.router)
    app.include_router(sql_api.router)
    app.include_router(semantic_api.router)
    app.include_router(chat_api.router)
    app.include_router(eval_api.router)
    app.include_router(settings_api.router)

    @app.get("/api/health")
    def health():
        return {"ok": True, "version": __version__}

    @app.get("/api/dialects")
    def dialects():
        from litequery.dialects.registry import supported_types
        return {"types": supported_types()}

    # optionally serve built frontend
    front = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if front.exists():
        app.mount("/", StaticFiles(directory=str(front), html=True), name="frontend")

    return app


app = create_app()


def main():
    """Console-script entrypoint (`litequery` / `python -m litequery.main`)."""
    import uvicorn
    uvicorn.run("litequery.main:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()

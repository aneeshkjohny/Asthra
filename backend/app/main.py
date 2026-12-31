"""Application factory: wires the MVC layers together, adds middleware,
serves the built frontend, and runs the server."""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import (
    __version__,
    config,
    datalock,
    logging_setup,
    ollama_version,
    private,
    programs,
    readiness,
    retention,
)
from . import database as db
from .controllers import (
    chat,
    conversations,
    data,
    kept_models,
    model_server,
    models,
    onnx_models,
    playground,
    projects,
    skills,
    uploads,
)
from .controllers import programs as programs_controller
from .models import extraction
from .onnx import store
from .security import LOOPBACK_HOSTS, LocalOnlyGuard
from .services import downloads, turns
from .services import playground as playground_service


@asynccontextmanager
async def lifespan(_: FastAPI):
    with datalock.hold():  # a restore waits until the server has stopped
        db.init_db()
        private.protect()
        extraction.forget_missing()
        store.forget_unfinished()
        programs.forget_unfinished()
        if config.RETENTION_DAYS:
            retention.remove_older_than(config.RETENTION_DAYS)
        await ollama_version.status()  # logs a warning if Ollama is out of date
        yield
        await downloads.stop_all()
        await playground_service.stop_all()
        await turns.stop_all("interrupted")


def create_app() -> FastAPI:
    logging_setup.setup()
    # No pages about the API: they load scripts from the internet.
    app = FastAPI(title="Asthra", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None)
    # No CORS: the UI is served from the same origin (dev mode goes through the Vite proxy).
    app.add_middleware(LocalOnlyGuard)
    app.add_middleware(logging_setup.RequestLog)  # added last, so it sees every request first

    # Controllers
    app.include_router(chat.router)
    app.include_router(conversations.router)
    app.include_router(projects.router)
    app.include_router(uploads.router)
    app.include_router(skills.router)
    app.include_router(data.router)
    app.include_router(model_server.router)
    app.include_router(models.router)
    app.include_router(onnx_models.router)
    app.include_router(kept_models.router)  # after the others: its paths have a part that can vary
    app.include_router(playground.router)
    app.include_router(programs_controller.router)

    @app.get("/api/health")
    async def health() -> dict:
        return {"status": "ok", "frontend_built": os.path.isdir(config.DIST_DIR),
                "ollama": await ollama_version.status()}

    @app.get("/api/ready")
    async def ready() -> JSONResponse:
        checks = await readiness.check()
        return JSONResponse({"checks": checks}, 200 if all(checks.values()) else 503)

    # Frontend (production build), if present
    if os.path.isdir(config.DIST_DIR):
        app.mount("/assets", StaticFiles(directory=os.path.join(config.DIST_DIR, "assets")),
                  name="assets")

        dist_root = os.path.realpath(config.DIST_DIR)
        index_html = os.path.join(dist_root, "index.html")

        @app.get("/{path:path}")
        async def spa_fallback(path: str):
            if path == "api" or path.startswith("api/"):
                raise HTTPException(404, "Not found")  # never answer an API call with the UI
            if path and "\x00" not in path:
                # realpath resolves "..", symlinks and absolute paths before the check.
                full = os.path.realpath(os.path.join(dist_root, path))
                if os.path.commonpath([dist_root, full]) == dist_root and os.path.isfile(full):
                    return FileResponse(full)
            return FileResponse(index_html)

    return app


app = create_app()


def run() -> None:
    import uvicorn
    if config.HOST not in LOOPBACK_HOSTS:
        raise SystemExit(
            f"Refusing to listen on {config.HOST}: Asthra has no authentication, "
            "so it only runs on 127.0.0.1. Unset ASTHRA_HOST."
        )
    private.for_new_files()
    # No access log: it records full addresses, which include what was searched for.
    uvicorn.run(app, host=config.HOST, port=config.PORT, access_log=False)

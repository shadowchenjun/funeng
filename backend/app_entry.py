"""容器入口补丁：在应用原有 FastAPI 实例上补充单端口静态站点托管。"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, ORJSONResponse
from fastapi.staticfiles import StaticFiles

from main import app as base_app

FRONTEND_DIST = Path("/app/frontend/dist")
ADMIN_DIST = Path("/app/admin/dist")

app = FastAPI(
    title=base_app.title,
    description=base_app.description,
    version=base_app.version,
    default_response_class=ORJSONResponse,
)
app.router.routes = base_app.router.routes


def _custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema
    app.openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    return app.openapi_schema


app.openapi = _custom_openapi


def _serve_spa(dist: Path, full_path: str):
    candidate = (dist / full_path).resolve()
    root = dist.resolve()
    if full_path and root in candidate.parents and candidate.is_file():
        return FileResponse(candidate)
    index = dist / "index.html"
    if index.is_file():
        return FileResponse(index)
    return ORJSONResponse(status_code=503, content={"detail": "static files are not built"})


def _mount_spa(prefix: str, dist: Path, name: str) -> None:
    assets = dist / "assets"
    if assets.is_dir():
        app.mount(f"{prefix}/assets", StaticFiles(directory=assets), name=f"{name}-assets")

    @app.get(prefix, include_in_schema=False)
    @app.get(f"{prefix}/{{full_path:path}}", include_in_schema=False)
    def spa_index(full_path: str = "", _dist: Path = dist):
        return _serve_spa(_dist, full_path)


_mount_spa("/admin-portal", ADMIN_DIST, "admin-portal")


@app.get("/{full_path:path}", include_in_schema=False)
def frontend_spa(full_path: str):
    if full_path.startswith(("api/", "health", "docs", "redoc", "openapi.json", "admin-portal/")):
        return ORJSONResponse(status_code=404, content={"detail": "Not Found"})
    return _serve_spa(FRONTEND_DIST, full_path)

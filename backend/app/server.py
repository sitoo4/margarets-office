"""Loopback-only, offline, read-only demo server."""

from pathlib import Path
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.encoders import jsonable_encoder

from app.services.inspection import build

ROOT = Path(__file__).resolve().parents[2] / "frontend" / "dist"
REGISTERED = frozenset(
    (
        "brand/harvey-headphones-coffee.jpg",
        "character/kenney-player/tile_0008-left.png",
        "character/kenney-player/tile_0008.png",
        "character/kenney-player/tile_0009-left.png",
        "character/kenney-player/tile_0009.png",
        "character/kenney-player/tile_0010-left.png",
        "character/kenney-player/tile_0010.png",
        "character/kenney-player/tile_0011.png",
        "character/walk-manifest.json",
        "fonts/neucha-1.otf",
        "fonts/TravelingTypewriter-1.ttf",
        "fonts/TravelingTypewriter-2.otf",
        "fonts/蒙纳中金体.otf",
        "frame-photos/frame-01.jpg",
        "frame-photos/frame-02.jpg",
        "frame-photos/frame-03.jpg",
        "frame-photos/frame-04.jpg",
        "frame-photos/frame-05.jpg",
        "frame-photos/frame-06.jpg",
        "frame-photos/frame-07.jpg",
        "frame-photos/frame-08.jpg",
        "frame-photos/frame-09.jpg",
        "frame-photos/frame-10.jpg",
        "ui/dialog-box.jpg",
        "ui/window-visitor-cutout.png",
        "white-door-grandma-panel.jpg",
        "white-door-office-left.jpg",
    )
)
PREFIX = "/api/pmo/snapshots"


@asynccontextmanager
async def lifespan(app: FastAPI):
    snapshot = jsonable_encoder(build())
    meta = snapshot["snapshot"]
    if meta["source"] != "simulation" or meta["publicApproved"]:
        raise RuntimeError("Refusing an unregistered source")
    app.state.bundles = set()
    entry = ROOT / "index.html"
    if entry.exists():
        chunks = set(
            re.findall(r"/assets/([A-Za-z0-9_-]+\.(?:js|css))", entry.read_text("utf8"))
        )
        for chunk in chunks:
            text = (ROOT / "assets" / chunk).read_text("utf8")
            app.state.bundles.update(re.findall(r"/assets/([a-zA-Z0-9_-]+\.png)", text))
        app.state.bundles.update(chunks)
    app.state.snapshot = snapshot
    yield


app = FastAPI(
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    redirect_slashes=False,
)


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.headers.get("host", "")
    if (
        request.client is None
        or request.client.host not in {"127.0.0.1", "::1"}
        or host != "127.0.0.1:5196"
        or request.headers.get("origin", "http://" + host) != "http://" + host
        or request.headers.get("sec-fetch-site") == "cross-site"
        or request.method != "GET"
        or request.scope["query_string"]
        or request.headers.get("transfer-encoding")
        or request.headers.get("content-length", "0") != "0"
    ):
        return JSONResponse({"detail": "Read-only local demo"}, status_code=403)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        }
    )
    return response


@app.get(PREFIX)
def list_snapshots():
    return {"snapshots": [app.state.snapshot["snapshot"]]}


@app.get(PREFIX + "/{snapshot_id}")
def inspection(snapshot_id: str):
    if snapshot_id != app.state.snapshot["snapshot"]["snapshotId"]:
        raise HTTPException(404)
    return app.state.snapshot


@app.get("/")
def home():
    if not (ROOT / "index.html").is_file():
        raise HTTPException(503, "Build the frontend first")
    return FileResponse(ROOT / "index.html")


@app.get("/assets/{name:path}")
def assets(name: str):
    # Match Vite bundles and registered illustration paths, never arbitrary files.
    base = (ROOT / "assets").resolve()
    if name not in REGISTERED and not (
        re.fullmatch(r"[A-Za-z0-9_-]+-[a-zA-Z0-9_-]{8}\.(js|css|png)", name)
        and name in app.state.bundles
    ):
        raise HTTPException(404)
    file = (base / name).resolve()
    if (
        not file.is_relative_to(base)
        or not file.is_file()
        or file.suffix.lower() not in {".js", ".css", ".jpg", ".png", ".otf", ".ttf"}
        and name != "character/walk-manifest.json"
    ):
        raise HTTPException(404)
    return FileResponse(file)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=5196, proxy_headers=False, access_log=False)

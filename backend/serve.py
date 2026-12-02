"""Serve a prebuilt single-page app and the API on one origin."""

from pathlib import Path
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from main import app

# The original API greeting remains available in API-only mode.
app.router.routes[:] = [r for r in app.routes if getattr(r, "path", None) != "/"]

DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"


@app.get("/study", include_in_schema=False)
@app.get("/{path:path}", include_in_schema=False)
def frontend(request: Request, path: str = ""):
    # API paths are registered first. Never use an HTML fallback for missing API or asset requests.
    if path.startswith("api/") or path in {"api", "health"}:
        raise HTTPException(404)
    asset = (DIST / path).resolve()
    if not asset.is_relative_to(DIST):
        raise HTTPException(404)
    if asset.is_file():
        return FileResponse(asset)
    if "." in Path(path).name:
        raise HTTPException(404)
    if not (DIST / "index.html").is_file():
        raise HTTPException(503, "请先构建 frontend")
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def add_frontend(app: FastAPI, folder: Path) -> None:
    """Serve the built React app from the API's own address, so the login cookie
    works without cross-site settings."""
    folder = folder.resolve()
    index = folder / "index.html"
    if not index.is_file():
        raise RuntimeError(f"FRONTEND_DIR has no index.html: {folder}")

    app.mount("/assets", StaticFiles(directory=folder / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404)
        file = (folder / path).resolve()
        if file.is_file() and file.is_relative_to(folder):
            return FileResponse(file)
        # React Router reads the address and shows the right page. The page must
        # not be cached, because it names the current build's asset files.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from common import call, service

app = service("frontend")
static = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static))
routes = {"users": "user", "products": "product", "inventory": "inventory",
          "cart": "cart", "orders": "order", "payments": "payment"}


@app.get("/")
def home():
    return FileResponse(static / "index.html")


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PATCH", "DELETE"])
async def forward(path: str, request: Request):
    parts = path.split("/")
    name = routes.get(parts[0])
    if not name or "lock" in parts or "batch" in parts or ".." in path:
        raise HTTPException(404)
    if parts[0] == "users" and parts[-1] == "orders":
        name = "order"
    body = await request.json() if request.method in ("POST", "PATCH") else None
    return await run_in_threadpool(call, name, "/" + path, request.method, body)
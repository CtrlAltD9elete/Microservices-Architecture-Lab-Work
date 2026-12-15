"""Shared HTTP and SQLite utilities. No cross-service database access."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles


PORTS = dict(user=8001, product=8002, cart=8003, inventory=8004,
             payment=8005, order=8006, frontend=8080)


def service(name):
    app = FastAPI(title=f"NeonGrid · {name.title()} Service", docs_url=None, redoc_url=None)
    app.mount("/swagger", StaticFiles(directory=Path(__file__).parent / "swagger"), name="swagger")

    @app.get("/docs", include_in_schema=False)
    def docs():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url, title=app.title,
            swagger_js_url="/swagger/swagger-ui-bundle.js",
            swagger_css_url="/swagger/swagger-ui.css",
            swagger_favicon_url="/swagger/favicon-32x32.png",
            swagger_ui_parameters={"validatorUrl": None},
        )

    @app.get("/health")
    def health():
        return {"status": "ok", "service": name}

    return app


@contextmanager
def database(name, write=False):
    folder = Path(os.getenv("DATA_DIR", ".runtime"))
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / (name + ".sqlite3"), timeout=10)
    db.row_factory = sqlite3.Row
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def one(db, query, *args):
    row = db.execute(query, args).fetchone()
    if row is None:
        raise HTTPException(404, "Запис не знайдено")
    return dict(row)


# One thread-safe connection pool per service process.
client = httpx.Client(trust_env=False)


def call(name, path, method="GET", data=None):
    default = f"http://127.0.0.1:{PORTS[name]}"
    base = os.getenv(name.upper() + "_URL", default)
    try:
        timeout = 20 if name == "order" else 6
        response = client.request(method, base + path, json=data, timeout=timeout)
        result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, f"Сервіс {name} недоступний") from exc
    if response.is_error:
        raise HTTPException(response.status_code, result.get("detail", "Помилка запиту"))
    return result

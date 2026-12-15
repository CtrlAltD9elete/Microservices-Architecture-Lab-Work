import json
from datetime import datetime, timezone
from threading import Lock

from fastapi import HTTPException
from pydantic import BaseModel, PositiveInt

from common import call, database, one, service

app = service("order")
checkout_lock = Lock()


class Order(BaseModel):
    user_id: PositiveInt


with database("order") as db:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS orders(
            id INTEGER PRIMARY KEY, user_id INTEGER, status TEXT, created_at TEXT,
            items TEXT DEFAULT '[]', total REAL DEFAULT 0, payment TEXT);
        CREATE UNIQUE INDEX IF NOT EXISTS active ON orders(user_id)
            WHERE status NOT IN ('paid','cancelled');
    """)


def unpack(row):
    result = dict(row)
    result["items"] = json.loads(result["items"])
    result["payment"] = json.loads(result["payment"] or "null")
    result["order_id"] = result["id"]
    return result


@app.get("/orders/{order_id}")
def read(order_id: int):
    with database("order") as db:
        return unpack(one(db, "SELECT * FROM orders WHERE id=?", order_id))


@app.get("/users/{user_id}/orders")
def history(user_id: int):
    with database("order") as db:
        return [unpack(r) for r in db.execute(
            "SELECT * FROM orders WHERE user_id=? AND status='paid' ORDER BY id DESC",
            (user_id,))]


def pending(uid):
    with database("order", True) as db:
        row = db.execute("""SELECT id FROM orders WHERE user_id=?
                         AND status NOT IN ('paid','cancelled')""", (uid,)).fetchone()
        if row:
            return row["id"]
        return db.execute("""INSERT INTO orders(user_id,status,created_at)
                          VALUES(?,'created',?)""",
                          (uid, datetime.now(timezone.utc).isoformat())).lastrowid


def save(oid, state, items, total, payment=None):
    with database("order") as db:
        db.execute("UPDATE orders SET status=?,items=?,total=?,payment=? WHERE id=?",
                   (state, json.dumps(items, ensure_ascii=False), total,
                    json.dumps(payment), oid))


@app.post("/orders")
def checkout(order: Order):
    uid = order.user_id
    call("user", f"/users/{uid}")
    with checkout_lock:
        oid = pending(uid)
        current = read(oid)
        path = f"/cart/{uid}/lock/{oid}"
        lines, total = current["items"], current["total"]
        payment = current["payment"]
        try:
            if current["status"] == "created":
                call("cart", path, "PUT")
                cart = call("cart", f"/cart/{uid}")
                if not cart:
                    raise HTTPException(400, "Кошик порожній")
                lines = [dict(product_id=i["product_id"], quantity=i["quantity"],
                              product_name=i["product"]["name"], price=i["product"]["price"],
                              subtotal=i["subtotal"]) for i in cart]
                total = round(sum(i["subtotal"] for i in lines), 2)
                call("inventory", "/inventory/batch", "POST",
                     {"order_id": oid, "items": lines})
                save(oid, "reserved", lines, total)
            if not payment:
                payment = call("payment", "/payments", "POST",
                               {"order_id": oid, "amount": total})
                save(oid, "clearing", lines, total, payment)
        except HTTPException as exc:
            # A timeout can mean an operation already succeeded.
            # Keep the order ID for an idempotent retry.
            if exc.status_code < 500:
                if read(oid)["status"] == "reserved":
                    call("inventory", f"/inventory/batch/{oid}", "DELETE")
                call("cart", path, "DELETE")
                save(oid, "cancelled", lines, total)
            raise
        call("cart", path + "?paid=true", "DELETE")
        save(oid, "paid", lines, total, payment)
        return read(oid)
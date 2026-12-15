import json

from fastapi import HTTPException
from pydantic import BaseModel, Field, PositiveInt

from common import call, database, one, service

app = service("inventory")


class Stock(BaseModel):
    product_id: PositiveInt
    quantity: int = Field(ge=0, le=1000000)


class Line(Stock):
    quantity: PositiveInt = Field(le=1000000)


class Batch(BaseModel):
    order_id: PositiveInt
    items: list[Line] = Field(min_length=1)


with database("inventory") as db:
    db.execute("CREATE TABLE IF NOT EXISTS stock(product_id INTEGER PRIMARY KEY, quantity INT)")
    db.execute("CREATE TABLE IF NOT EXISTS holds(order_id INTEGER PRIMARY KEY, items TEXT)")
    db.executemany("INSERT OR IGNORE INTO stock VALUES(?,?)",
                   enumerate([12, 6, 18, 9, 16, 4, 7, 8, 5], 1))


@app.post("/inventory")
def set_stock(item: Stock):
    call("product", f"/products/{item.product_id}")
    with database("inventory", True) as db:
        db.execute("INSERT OR REPLACE INTO stock VALUES(?,?)", (item.product_id, item.quantity))
    return item


@app.get("/inventory")
def stock():
    with database("inventory") as db:
        return [dict(r) for r in db.execute("SELECT * FROM stock")]


@app.get("/inventory/{product_id}")
def available(product_id: int):
    with database("inventory") as db:
        return one(db, "SELECT * FROM stock WHERE product_id=?", product_id)


def deduct(db, item):
    change = db.execute("""UPDATE stock SET quantity=quantity-?
                           WHERE product_id=? AND quantity>=?""",
                        (item.quantity, item.product_id, item.quantity))
    if not change.rowcount:
        raise HTTPException(409, f"Недостатньо товару №{item.product_id} на складі")


@app.post("/inventory/reserve")
def reserve(item: Line):
    with database("inventory", True) as db:
        deduct(db, item)
        return one(db, "SELECT * FROM stock WHERE product_id=?", item.product_id)


@app.post("/inventory/batch")
def reserve_order(batch: Batch):
    with database("inventory", True) as db:
        old = db.execute("SELECT items FROM holds WHERE order_id=?", (batch.order_id,)).fetchone()
        items = json.dumps([i.model_dump() for i in batch.items])
        if old:
            if old["items"] != items:
                raise HTTPException(409, "Інший склад замовлення")
        else:
            for item in batch.items:
                deduct(db, item)
            db.execute("INSERT INTO holds VALUES(?,?)", (batch.order_id, items))
    return {"reserved": True}


@app.delete("/inventory/batch/{order_id}")
def release(order_id: int):
    with database("inventory", True) as db:
        row = db.execute("SELECT items FROM holds WHERE order_id=?", (order_id,)).fetchone()
        if row:
            for item in json.loads(row["items"]):
                db.execute("UPDATE stock SET quantity=quantity+? WHERE product_id=?",
                           (item["quantity"], item["product_id"]))
            db.execute("DELETE FROM holds WHERE order_id=?", (order_id,))
    return {"released": bool(row)}

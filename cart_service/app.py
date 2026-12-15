from fastapi import HTTPException
from pydantic import BaseModel, Field, PositiveInt

from common import call, database, one, service

app = service("cart")


class Count(BaseModel):
    quantity: int = Field(gt=0, le=1000000)


class Item(Count):
    user_id: PositiveInt
    product_id: PositiveInt
    quantity: int = Field(default=1, gt=0, le=1000000)


with database("cart") as db:
    db.executescript("""
        CREATE TABLE IF NOT EXISTS items(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            product_id INTEGER, quantity INTEGER, UNIQUE(user_id,product_id));
        CREATE TABLE IF NOT EXISTS locks(user_id INTEGER PRIMARY KEY, order_id INTEGER);
    """)


def editable(db, uid):
    if db.execute("SELECT 1 FROM locks WHERE user_id=?", (uid,)).fetchone():
        raise HTTPException(409, "Триває оформлення замовлення")


@app.post("/cart/items")
def add(item: Item):
    call("user", f"/users/{item.user_id}")
    call("product", f"/products/{item.product_id}")
    with database("cart", True) as db:
        editable(db, item.user_id)
        db.execute("""INSERT INTO items(user_id,product_id,quantity) VALUES(?,?,?)
                   ON CONFLICT(user_id,product_id)
                   DO UPDATE SET quantity=quantity+excluded.quantity""",
                   (item.user_id, item.product_id, item.quantity))
        row = one(db, "SELECT * FROM items WHERE user_id=? AND product_id=?",
                  item.user_id, item.product_id)
        if row["quantity"] > 1000000:
            raise HTTPException(422, "Завелика кількість")
        return row


@app.patch("/cart/items/{item_id}")
def change(item_id: int, update: Count):
    with database("cart", True) as db:
        editable(db, one(db, "SELECT * FROM items WHERE id=?", item_id)["user_id"])
        db.execute("UPDATE items SET quantity=? WHERE id=?", (update.quantity, item_id))
        return one(db, "SELECT * FROM items WHERE id=?", item_id)


@app.delete("/cart/items/{item_id}")
def remove(item_id: int):
    with database("cart", True) as db:
        editable(db, one(db, "SELECT * FROM items WHERE id=?", item_id)["user_id"])
        db.execute("DELETE FROM items WHERE id=?", (item_id,))
    return {"deleted": True}


@app.get("/cart/{user_id}")
def items(user_id: int):
    with database("cart") as db:
        rows = [dict(r) for r in db.execute("SELECT * FROM items WHERE user_id=?", (user_id,))]
    if rows:
        products = {p["id"]: p for p in call("product", "/products")}
        for row in rows:
            product = products.get(row["product_id"])
            if not product:
                raise HTTPException(409, "Товар недоступний")
            row.update(product=product, subtotal=round(row["quantity"] * product["price"], 2))
    return rows


@app.delete("/cart/{user_id}")
def clear(user_id: int):
    with database("cart", True) as db:
        editable(db, user_id)
        db.execute("DELETE FROM items WHERE user_id=?", (user_id,))
    return {"cleared": True}


@app.put("/cart/{user_id}/lock/{order_id}")
def lock(user_id: int, order_id: int):
    with database("cart", True) as db:
        db.execute("INSERT OR IGNORE INTO locks VALUES(?,?)", (user_id, order_id))
        current = one(db, "SELECT * FROM locks WHERE user_id=?", user_id)
        if current["order_id"] != order_id:
            raise HTTPException(409, "Кошик зайнятий")
    return current


@app.delete("/cart/{user_id}/lock/{order_id}")
def unlock(user_id: int, order_id: int, paid: bool = False):
    with database("cart", True) as db:
        removed = db.execute("DELETE FROM locks WHERE user_id=? AND order_id=?",
                             (user_id, order_id)).rowcount
        if paid and removed:
            db.execute("DELETE FROM items WHERE user_id=?", (user_id,))
    return {"unlocked": bool(removed)}
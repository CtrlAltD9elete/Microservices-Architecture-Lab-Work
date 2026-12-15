from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, PositiveInt, Field

from common import database, one, service

app = service("payment")


class Payment(BaseModel):
    order_id: PositiveInt
    amount: float = Field(gt=0, multiple_of=0.01)


with database("payment") as db:
    db.execute("""CREATE TABLE IF NOT EXISTS payments(
        order_id INTEGER PRIMARY KEY, payment_id TEXT, amount REAL,
        status TEXT, created_at TEXT)""")


@app.post("/payments")
def simulate(payment: Payment):
    with database("payment", True) as db:
        db.execute("INSERT OR IGNORE INTO payments VALUES(?,?,?,'paid',?)",
                   (payment.order_id, str(uuid4()), payment.amount,
                    datetime.now(timezone.utc).isoformat()))
        row = one(db, "SELECT * FROM payments WHERE order_id=?", payment.order_id)
        if row["amount"] != payment.amount:
            raise HTTPException(409, "Сума платежу не збігається")
        return row


@app.get("/payments/order/{order_id}")
def receipt(order_id: int):
    with database("payment") as db:
        return one(db, "SELECT * FROM payments WHERE order_id=?", order_id)

import sqlite3

from fastapi import HTTPException
from pydantic import BaseModel, Field, ConfigDict

from common import database, one, service

app = service("user")


class User(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=60)
    email: str = Field(max_length=140, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


with database("user") as db:
    db.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE COLLATE NOCASE)""")
    db.execute("INSERT OR IGNORE INTO users VALUES(1,'Гість','demo@example.org')")


@app.post("/users", status_code=201)
def register(user: User):
    with database("user") as db:
        try:
            uid = db.execute("INSERT INTO users(name,email) VALUES(?,?)",
                             (user.name, user.email)).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Цю адресу вже зареєстровано")
        return {"id": uid, **user.model_dump()}


@app.get("/users")
def users():
    with database("user") as db:
        return [dict(r) for r in db.execute("SELECT * FROM users ORDER BY id")]


@app.get("/users/{user_id}")
def profile(user_id: int):
    with database("user") as db:
        return one(db, "SELECT * FROM users WHERE id=?", user_id)

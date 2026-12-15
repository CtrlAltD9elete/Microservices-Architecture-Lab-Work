from pydantic import BaseModel, ConfigDict, Field

from common import database, one, service

app = service("product")


class Product(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=90)
    description: str = Field(default="", max_length=400)
    category: str = Field(default="Інше", min_length=1, max_length=40)
    price: float = Field(gt=0, le=10000000, multiple_of=0.01)


catalog = [
    ("Pulse X1", "Бездротові навушники · ANC · 40 год", "Аудіо", 4299),
    ("Strix Nova 16", 'Ноутбук · 16″ QHD · 32 ГБ · 1 ТБ', "Ноутбуки", 54999),
    ("Viper Air", "Ігрова миша · 26 000 DPI · 54 г", "Периферія", 2199),
    ("Spectre K68", "Механічна клавіатура · RGB · 68 клавіш", "Периферія", 3499),
    ("Echo Buds Pro", "Вакуумні навушники · ANC · IP54", "Аудіо", 2899),
    ("Horizon 27", "Монітор · 27″ QHD · IPS · 180 Гц", "Монітори", 12499),
    ("Drift S", "Геймпад · Bluetooth · USB-C", "Периферія", 2499),
    ("Orbit Watch", "Годинник · AMOLED · GPS · 5 ATM", "Гаджети", 5399),
    ("Ion Ultra", "Смартфон · 6,7″ OLED · 256 ГБ", "Гаджети", 27999),
]

with database("product") as db:
    db.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY, name TEXT, description TEXT,
        category TEXT, price REAL, image INTEGER)""")
    db.executemany("INSERT OR IGNORE INTO products VALUES(?,?,?,?,?,?)",
                   [(i, *p, i) for i, p in enumerate(catalog, 1)])


@app.post("/products", status_code=201)
def create(product: Product):
    with database("product") as db:
        pid = db.execute("""INSERT INTO products(name,description,category,price)
                         VALUES(:name,:description,:category,:price)""",
                         product.model_dump()).lastrowid
        return {"id": pid, **product.model_dump(), "image": None}


@app.get("/products")
def catalog_list():
    with database("product") as db:
        return [dict(r) for r in db.execute("SELECT * FROM products ORDER BY id")]


@app.get("/products/{product_id}")
def detail(product_id: int):
    with database("product") as db:
        return one(db, "SELECT * FROM products WHERE id=?", product_id)

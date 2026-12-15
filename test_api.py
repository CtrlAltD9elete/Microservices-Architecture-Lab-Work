"""Integration tests against running NeonGrid services with isolated test entities."""
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
import httpx


def req(port, path, data=None, expect=200, method=None):
    r = httpx.request(method or ("GET" if data is None else "POST"),
                      f"http://127.0.0.1:{port}{path}", json=data,
                      timeout=15, trust_env=False)
    assert r.status_code == expect, (path, r.status_code, r.text)
    return r.json()


def run():
    for port in range(8001, 8007):
        assert req(port, "/health")["status"] == "ok"
        assert req(port, "/openapi.json")["paths"]
    assert req(8080, "/health")["service"] == "frontend"
    print("OK 7 services and 6 API schemas")
    user = {"name": "Test", "email": f"test-{uuid4().hex[:8]}@example.org"}
    uid = req(8001, "/users", user, 201)["id"]
    req(8001, "/users", user, 409)
    print("OK registration and duplicate email")
    pid = req(8002, "/products", {"name": "USB Hub", "price": 749.50}, 201)["id"]
    req(8004, "/inventory", {"product_id": pid, "quantity": 10})
    order = {"user_id": uid}
    item = {**order, "product_id": pid}
    path = f"/cart/{uid}"
    req(8003, "/cart/items", {**item, "quantity": 0}, 422)
    req(8003, "/cart/items", {**item, "product_id": 999999999}, 404)
    print("OK invalid quantity and unknown product")
    for _ in range(2):
        req(8003, "/cart/items", item)
    cart = req(8003, path)
    assert len(cart) == 1 and cart[0]["quantity"] == 2 and cart[0]["subtotal"] == 1499
    result = req(8006, "/orders", order)
    oid = result["id"]
    payment = req(8005, f"/payments/order/{oid}")
    assert result["status"] == "paid" and result["total"] == payment["amount"] == 1499
    assert req(8004, f"/inventory/{pid}")["quantity"] == 8
    assert req(8003, path) == []
    assert req(8006, f"/users/{uid}/orders") == [result]
    print("OK order", oid, "product", pid, "2 x 749.50 = 1499, stock 10 -> 8, cart []")
    assert req(8005, "/payments", {"order_id": oid, "amount": 1499}) == payment
    req(8005, "/payments", {"order_id": oid, "amount": 1}, 409)
    req(8006, "/orders", order, 400)
    print("OK repeated payment, changed amount and empty cart")
    pid2 = req(8002, "/products", {"name": "Cable", "price": 90}, 201)["id"]
    req(8004, "/inventory", {"product_id": pid2, "quantity": 1})
    req(8003, "/cart/items", item)
    last = req(8003, "/cart/items", {**item, "product_id": pid2, "quantity": 2})
    req(8006, "/orders", order, 409)
    assert req(8004, f"/inventory/{pid}")["quantity"] == 8
    assert req(8004, f"/inventory/{pid2}")["quantity"] == 1
    assert len(req(8003, path)) == 2 and len(req(8006, f"/users/{uid}/orders")) == 1
    print("OK rollback of two lines, stock 8 and 1, cart intact")
    req(8003, f"/cart/items/{last['id']}", method="DELETE")
    req(8003, path, method="DELETE")
    with ThreadPoolExecutor(2) as pool:
        def reserve(_):
            return httpx.post("http://127.0.0.1:8004/inventory/reserve",
                              json={"product_id": pid2, "quantity": 1},
                              trust_env=False).status_code
        assert sorted(pool.map(reserve, range(2))) == [200, 409]
    assert req(8004, f"/inventory/{pid2}")["quantity"] == 0
    print("OK concurrent requests for last item, HTTP 200 and 409")


if __name__ == "__main__":
    run()
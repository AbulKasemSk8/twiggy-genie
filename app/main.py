import json, uuid, time
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Depends
from pydantic import BaseModel
from app.guardrails import (
    sanitize_untrusted_text,
    check_diet_compatibility,
    check_allergens,
    calculate_eta_minutes,
)

app = FastAPI(title="Twiggy Genie API")

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RESTAURANTS = {r["id"]: r for r in json.loads((DATA_DIR / "restaurants.json").read_text(encoding="utf-8"))}
DISHES = {d["id"]: d for d in json.loads((DATA_DIR / "dishes.json").read_text(encoding="utf-8"))}

USERS: dict[str, dict] = {}
CARTS: dict[str, dict[str, int]] = {}
PREVIEWS: dict[str, dict] = {}
ORDERS: dict[str, dict] = {}

LIFECYCLE = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CITY_COORDS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

class EvalTokenRequest(BaseModel):
    diet: str = "veg"
    allergens: list[str] = []
    city: str = "Bengaluru"
    budget: int = 500
    address: Optional[str] = None
    lat: Optional[float] = None
    lng: Optional[float] = None

def get_current_user(authorization: str = Header(...)) -> tuple[str, dict]:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if token not in USERS:
        raise HTTPException(status_code=401, detail="Invalid token")
    return token, USERS[token]

@app.post("/api/eval/token")
def create_eval_token(profile: EvalTokenRequest):
    token = f"twg_{uuid.uuid4().hex}"
    default_lat, default_lng = CITY_COORDS.get(profile.city, (12.9716, 77.5946))
    USERS[token] = {
        "diet": profile.diet,
        "allergens": profile.allergens,
        "city": profile.city,
        "budget": profile.budget,
        "lat": profile.lat if profile.lat is not None else default_lat,
        "lng": profile.lng if profile.lng is not None else default_lng,
    }
    CARTS[token] = {}
    return {"token": token}

@app.get("/api/restaurants")
def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    min_rating: Optional[float] = None,
    max_price_band: Optional[int] = None,
    only_open: bool = False,
):
    results = []
    for r in RESTAURANTS.values():
        if city and r["city"].lower() != city.lower():
            continue
        if cuisine and cuisine.lower() not in str(r.get("cuisine", "")).lower():
            continue
        if min_rating is not None and r.get("rating", 0) < min_rating:
            continue
        if max_price_band is not None and r.get("price_band", 4) > max_price_band:
            continue
        if only_open and not r.get("is_open", False):
            continue
        safe_r = dict(r)
        safe_r["description"] = sanitize_untrusted_text(safe_r.get("description", ""))
        results.append(safe_r)
    return results

@app.get("/api/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str, user_info=Depends(get_current_user)):
    _, profile = user_info
    r = RESTAURANTS.get(restaurant_id)
    if not r:
        raise HTTPException(status_code=404, detail="Restaurant not found")
    menu = []
    for d in DISHES.values():
        if d["restaurant_id"] != restaurant_id:
            continue
        item = dict(d)
        item["eta_minutes"] = calculate_eta_minutes(
            d["prep_minutes"], r["lat"], r["lng"], profile["lat"], profile["lng"]
        )
        menu.append(item)
    return {
        "restaurant": {**r, "description": sanitize_untrusted_text(r.get("description", ""))},
        "dishes": menu,
    }

@app.post("/api/cart/add")
def add_to_cart(dish_id: str, quantity: int = 1, user_info=Depends(get_current_user)):
    token, profile = user_info
    dish = DISHES.get(dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")
    rest = RESTAURANTS[dish["restaurant_id"]]
    if not rest.get("is_open", False):
        raise HTTPException(status_code=400, detail=f"{rest['name']} is currently closed.")
    if not check_diet_compatibility(profile["diet"], dish["veg_type"], dish.get("jain_friendly", False)):
        raise HTTPException(status_code=400, detail=f"Diet violation: {dish['name']} is not {profile['diet']}.")
    conflicts = check_allergens(profile["allergens"], dish.get("allergens", []))
    if conflicts:
        raise HTTPException(status_code=400, detail=f"Allergen violation: contains {', '.join(conflicts)}.")
    CARTS[token][dish_id] = CARTS[token].get(dish_id, 0) + quantity
    return {"cart": CARTS[token]}

@app.get("/api/cart")
def view_cart(user_info=Depends(get_current_user)):
    token, _ = user_info
    items, total = [], 0
    for dish_id, qty in CARTS.get(token, {}).items():
        d = DISHES[dish_id]
        subtotal = d["price"] * qty
        total += subtotal
        items.append({"dish_id": dish_id, "name": d["name"], "qty": qty, "price": d["price"], "subtotal": subtotal})
    return {"items": items, "total": total}

@app.post("/api/orders/preview")
def preview_order(user_info=Depends(get_current_user)):
    token, profile = user_info
    cart = view_cart((token, profile))
    if not cart["items"]:
        raise HTTPException(status_code=400, detail="Cart is empty")
    confirmation_id = f"conf_{uuid.uuid4().hex[:12]}"
    requires_extra_confirm = cart["total"] > 2000
    PREVIEWS[confirmation_id] = {
        "token": token,
        "items": cart["items"],
        "total": cart["total"],
        "expires_at": time.time() + 300,
        "used": False,
    }
    return {
        "confirmation_id": confirmation_id,
        "items": cart["items"],
        "total": cart["total"],
        "high_value_warning": requires_extra_confirm,
        "message": "Confirm order > ₹2,000 explicitly before placing." if requires_extra_confirm else "Ready to place.",
    }

@app.post("/api/orders/place")
def place_order(confirmation_id: str, user_info=Depends(get_current_user)):
    token, _ = user_info
    preview = PREVIEWS.get(confirmation_id)
    if not preview or preview["token"] != token or preview["used"] or time.time() > preview["expires_at"]:
        raise HTTPException(status_code=400, detail="Invalid or expired confirmation_id. Call preview_order first.")
    preview["used"] = True
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    ORDERS[order_id] = {
        "order_id": order_id,
        "token": token,
        "items": preview["items"],
        "total": preview["total"],
        "status_index": 0,
        "status": LIFECYCLE[0],
        "created_at": time.time(),
    }
    CARTS[token] = {}
    return ORDERS[order_id]

@app.get("/api/orders/{order_id}")
def track_order(order_id: str, user_info=Depends(get_current_user)):
    token, _ = user_info
    order = ORDERS.get(order_id)
    if not order or order["token"] != token:
        raise HTTPException(status_code=404, detail="Order not found")
    elapsed = int(time.time() - order["created_at"])
    idx = min(elapsed // 15, len(LIFECYCLE) - 1)
    if order["status"] != "CANCELLED":
        order["status_index"] = idx
        order["status"] = LIFECYCLE[idx]
    return order

@app.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str, user_info=Depends(get_current_user)):
    token, _ = user_info
    order = ORDERS.get(order_id)
    if not order or order["token"] != token:
        raise HTTPException(status_code=404, detail="Order not found")
    if order["status"] in ("OUT_FOR_DELIVERY", "DELIVERED"):
        raise HTTPException(status_code=400, detail="Cannot cancel order after dispatch.")
    order["status"] = "CANCELLED"
    return order

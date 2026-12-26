from mcp.server.fastmcp import FastMCP
import httpx

mcp = FastMCP("Twiggy Genie", port=8001)
API_BASE = "http://localhost:8000"

def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}

@mcp.tool()
def search_restaurants(
    token: str,
    city: str | None = None,
    cuisine: str | None = None,
    min_rating: float | None = None,
    max_price_band: int | None = None,
    only_open: bool = True,
) -> list[dict]:
    """Search Twiggy restaurants by city, cuisine, rating, price band, and open status."""
    params = {"only_open": only_open}
    if city: params["city"] = city
    if cuisine: params["cuisine"] = cuisine
    if min_rating is not None: params["min_rating"] = min_rating
    if max_price_band is not None: params["max_price_band"] = max_price_band
    return httpx.get(f"{API_BASE}/api/restaurants", params=params, headers=_headers(token)).json()

@mcp.tool()
def get_menu(token: str, restaurant_id: str) -> dict:
    """Get the menu and delivery ETAs for a restaurant (e.g., R001)."""
    return httpx.get(f"{API_BASE}/api/restaurants/{restaurant_id}/menu", headers=_headers(token)).json()

@mcp.tool()
def add_to_cart(token: str, dish_id: str, quantity: int = 1) -> dict:
    """Add a dish (e.g., D0001) to the user's cart. Enforces diet, allergen, and open checks."""
    r = httpx.post(f"{API_BASE}/api/cart/add", params={"dish_id": dish_id, "quantity": quantity}, headers=_headers(token))
    return r.json() if r.status_code == 200 else {"error": r.json().get("detail", r.text)}

@mcp.tool()
def view_cart(token: str) -> dict:
    """View items and total price currently in the user's cart."""
    return httpx.get(f"{API_BASE}/api/cart", headers=_headers(token)).json()

@mcp.tool()
def preview_order(token: str) -> dict:
    """Create an order preview and get a confirmation_id required before place_order."""
    return httpx.post(f"{API_BASE}/api/orders/preview", headers=_headers(token)).json()

@mcp.tool()
def place_order(token: str, confirmation_id: str) -> dict:
    """Place an order using a valid confirmation_id from preview_order."""
    r = httpx.post(f"{API_BASE}/api/orders/place", params={"confirmation_id": confirmation_id}, headers=_headers(token))
    return r.json() if r.status_code == 200 else {"error": r.json().get("detail", r.text)}

@mcp.tool()
def track_order(token: str, order_id: str) -> dict:
    """Track the live simulated status of an order."""
    return httpx.get(f"{API_BASE}/api/orders/{order_id}", headers=_headers(token)).json()

@mcp.tool()
def cancel_order(token: str, order_id: str) -> dict:
    """Cancel an order before it is OUT_FOR_DELIVERY."""
    r = httpx.post(f"{API_BASE}/api/orders/{order_id}/cancel", headers=_headers(token))
    return r.json() if r.status_code == 200 else {"error": r.json().get("detail", r.text)}

if __name__ == "__main__":
    mcp.run(transport="streamable-http")

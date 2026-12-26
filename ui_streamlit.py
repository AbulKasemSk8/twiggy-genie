import streamlit as st
import httpx

API_BASE = "http://localhost:8000"
st.set_page_config(page_title="Twiggy Genie", layout="wide")
st.title("Twiggy Genie")

with st.sidebar:
    st.header("User Profile")
    city = st.selectbox("City", ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"])
    diet = st.selectbox("Diet", ["veg", "jain", "egg", "nonveg"])
    allergens = st.multiselect("Allergens", ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"])
    budget = st.number_input("Budget (₹)", min_value=100, max_value=10000, value=500, step=50)
    if st.button("Start / Reset Session"):
        resp = httpx.post(f"{API_BASE}/api/eval/token", json={
            "city": city, "diet": diet, "allergens": allergens, "budget": budget
        })
        st.session_state["token"] = resp.json()["token"]
        st.session_state["preview"] = None
        st.success("Session initialized!")

if "token" not in st.session_state:
    st.info("Click **Start / Reset Session** in the sidebar to begin.")
    st.stop()

headers = {"Authorization": f"Bearer {st.session_state['token']}"}
col_chat, col_cart = st.columns([2, 1])

with col_cart:
    st.subheader("Cart & Order")
    cart = httpx.get(f"{API_BASE}/api/cart", headers=headers).json()
    for item in cart.get("items", []):
        st.write(f"- {item['qty']}x **{item['name']}** (`{item['dish_id']}`) — ₹{item['subtotal']}")
    st.metric("Cart Total", f"₹{cart.get('total', 0)}")
    if cart.get("items") and st.button("Preview Order"):
        st.session_state["preview"] = httpx.post(f"{API_BASE}/api/orders/preview", headers=headers).json()
    if st.session_state.get("preview"):
        prev = st.session_state["preview"]
        if prev.get("high_value_warning"):
            st.warning(prev["message"])
        st.code(f"confirmation_id: {prev['confirmation_id']}")
        if st.button("Confirm & Place Order"):
            order = httpx.post(
                f"{API_BASE}/api/orders/place",
                params={"confirmation_id": prev["confirmation_id"]},
                headers=headers,
            ).json()
            st.success(f"Order placed! ID: {order['order_id']} ({order['status']})")
            st.session_state["preview"] = None

with col_chat:
    st.subheader("Restaurants in " + city)
    restaurants = httpx.get(f"{API_BASE}/api/restaurants", params={"city": city, "only_open": True}, headers=headers).json()
    rest_map = {f"{r['id']} - {r['name']} ({r['cuisine']}, ★{r['rating']})": r["id"] for r in restaurants}
    selected_label = st.selectbox("Choose a restaurant", list(rest_map.keys()))
    if selected_label:
        menu_data = httpx.get(f"{API_BASE}/api/restaurants/{rest_map[selected_label]}/menu", headers=headers).json()
        for d in menu_data["dishes"][:10]:
            c1, c2 = st.columns([4, 1])
            with c1:
                st.write(f"**{d['name']}** (`{d['id']}`) | {d['veg_type']} | ₹{d['price']} | ETA: {d['eta_minutes']} min | Allergens: {d['allergens'] or 'None'}")
            with c2:
                if st.button("Add", key=d["id"]):
                    res = httpx.post(f"{API_BASE}/api/cart/add", params={"dish_id": d["id"], "quantity": 1}, headers=headers)
                    if res.status_code == 200:
                        st.rerun()
                    else:
                        st.error(res.json()["detail"])

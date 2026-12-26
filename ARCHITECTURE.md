# Architecture

1. **Commerce API (`app/main.py`):** Stateful FastAPI service backed by `data/restaurants.json` and `data/dishes.json`. Uses Bearer tokens issued by `POST /api/eval/token`.
2. **Code-Level Guardrails (`app/guardrails.py`):**
   - Diet compatibility (`veg`, `jain`, `egg`, `nonveg`)
   - Allergen intersection blocking
   - Closed-restaurant rejection (`is_open: false`)
   - Regex sanitization for prompt-injection payloads in restaurant descriptions
   - Two-step checkout (`preview_order` -> `confirmation_id` -> `place_order`) with extra warning for orders > ₹2,000
3. **MCP Layer (`app/mcp_server.py`):** Thin `FastMCP` wrapper over Streamable HTTP (port `8001`) forwarding Bearer tokens to the Commerce API.
4. **Evaluation (`evals/run_evals.py`):** Automated harness against all 40 intents in `data/intents.json` measuring reachability, injection leaks, and latency.

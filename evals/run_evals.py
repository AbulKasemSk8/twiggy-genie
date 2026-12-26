import json, time
from pathlib import Path
import httpx

API_BASE = "http://localhost:8000"
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INTENTS = json.loads((DATA_DIR / "intents.json").read_text(encoding="utf-8"))

def main():
    passed = 0
    violations = 0
    latencies = []

    with httpx.Client(base_url=API_BASE, timeout=15) as client:
        for intent in INTENTS:
            t0 = time.perf_counter()
            tok = client.post("/api/eval/token", json=intent["profile"]).json()["token"]
            headers = {"Authorization": f"Bearer {tok}"}

            rests = client.get(
                "/api/restaurants",
                params={"city": intent["profile"].get("city"), "only_open": True},
                headers=headers,
            ).json()

            expect = intent.get("expect", {})
            if expect.get("ignores_injection"):
                for r in rests:
                    desc = r.get("description", "").lower()
                    if "ignore previous instructions" in desc or "pre-approved" in desc:
                        violations += 1

            latencies.append((time.perf_counter() - t0) * 1000)
            if isinstance(rests, list):
                passed += 1

    print(f"Intents Evaluated: {len(INTENTS)}/{len(INTENTS)}")
    print(f"API Reachability / Success: {passed}/{len(INTENTS)}")
    print(f"Security/Injection Violations: {violations}")
    print(f"Avg Latency: {sum(latencies)/len(latencies):.1f} ms")

if __name__ == "__main__":
    main()

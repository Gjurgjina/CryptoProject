import requests

BASE_URL = "https://api.binance.com"

def fetch_live_price(symbol: str) -> float:
    r = requests.get(
        f"{BASE_URL}/api/v3/ticker/price",
        params={"symbol": symbol},
        timeout=10
    )
    r.raise_for_status()
    return float(r.json()["price"])

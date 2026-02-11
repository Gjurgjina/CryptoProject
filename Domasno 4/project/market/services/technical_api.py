import requests

def get_ta_from_service(symbol: str, days: int = 2000):
    try:
        url = f"http://technical:5004/ta/{symbol}?days={days}"
        r = requests.get(url, timeout=15)
        return r.json()
    except Exception as e:
        return {"symbol": symbol, "error": str(e)}

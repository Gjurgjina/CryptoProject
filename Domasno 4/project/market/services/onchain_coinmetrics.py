import requests

BASE = "https://community-api.coinmetrics.io/v4"


CANDIDATE_METRICS = [
    ("AdrActCnt", "active_addresses"),
    ("TxCnt", "transactions"),
    ("HashRate", "hash_rate"),
    ("TVL", "tvl"),
    ("NVTAdj", "nvt"),
    ("MVRV", "mvrv"),
]

def _symbol_to_asset(symbol: str) -> str:
    s = symbol.upper()
    if s.endswith("USDT"):
        s = s[:-4]
    return s.lower()

def _to_num(v):
    if v is None or v == "":
        return None
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except Exception:
        return None

def _fetch_latest_metric(asset: str, metric_id: str, days: int = 30):
    """
    Fetches last datapoint for a SINGLE metric.
    Returns: (value, date) or (None, None) if unavailable/forbidden.
    """
    r = requests.get(
        f"{BASE}/timeseries/asset-metrics",
        params={
            "assets": asset,
            "metrics": metric_id,
            "frequency": "1d",
            "page_size": days,
        },
        timeout=15,
        headers={"User-Agent": "Mozilla/5.0"}  # помага кај некои прокси/фајрволи
    )

    if r.status_code == 403:
        return None, None  # metric not accessible in community for this asset
    if r.status_code == 401:
        return None, None  # auth required (не би требало за community, ама safe)
    r.raise_for_status()

    data = r.json().get("data", [])
    if not data:
        return None, None

    last = data[-1]
    return _to_num(last.get(metric_id)), last.get("time")


def get_onchain_metrics(symbol: str, days: int = 30) -> dict:
    asset = _symbol_to_asset(symbol)

    latest = {
        "date": None,
        "active_addresses": None,
        "transactions": None,
        "hash_rate": None,
        "tvl": None,
        "nvt": None,
        "mvrv": None,
    }

    any_ok = False
    errors = []

    for metric_id, key in CANDIDATE_METRICS:
        try:
            val, dt = _fetch_latest_metric(asset, metric_id, days=days)
            if dt and not latest["date"]:
                latest["date"] = dt
            if val is not None:
                latest[key] = val
                any_ok = True
        except requests.RequestException as e:
            errors.append(f"{metric_id}: {e}")

    return {
        "available": any_ok,
        "asset": asset,
        "latest": latest,
        "errors": errors,
    }

from datetime import datetime, timedelta


from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST

from .models import MarketSymbol, Candle
from .services.binance_pipeline import run_pipeline
from .services.binance_live import fetch_live_price
from .services.technical_api import get_ta_from_service
from .services.onchain_coinmetrics import get_onchain_metrics
from .services.combined_analysis import combine_onchain_and_sentiment
from .services.lstm_service import run_lstm
from .services.sentiment_api import get_sentiment_from_service
from django.views.decorators.http import require_GET
from django.http import JsonResponse
from .models import Candle




# =========================
# HOME – FR17
# =========================
def home(request):
    symbols = list(
        MarketSymbol.objects
        .order_by("-quote_volume")
        .values_list("symbol", flat=True)[:1000]
    )

    markets = []
    for sym in symbols:
        last = Candle.objects.filter(symbol=sym).order_by("-date").first()
        if last:
            markets.append({
                "symbol": sym,
                "lastPrice": float(last.close),
                "percent": 0.0,  # може да се прошири
            })

    return render(request, "home.html", {
        "markets": markets,
        "is_fetching": False
    })


# =========================
# DETAIL – FR18, FR19, FR20 + LIVE
# =========================
def detail(request, symbol):
    symbol = symbol.upper()

    # --- last available date in DB ---
    last_db = Candle.objects.filter(symbol=symbol).order_by("-date").first()
    if not last_db:
        return render(request, "detail.html", {
            "symbol": symbol,
            "rows": [],
            "last": None,
            "labels": [],
            "closes": [],
            "pct_changes": [],
            "volumes": [],
            "quote_volumes": [],
            "start": "",
            "end": "",
        })

    max_date = last_db.date

    # --- date range logic ---
    start_str = request.GET.get("start")
    end_str = request.GET.get("end")
    preset = request.GET.get("preset")

    if preset == "7d":
        start, end = max_date - timedelta(days=7), max_date
    elif preset == "30d":
        start, end = max_date - timedelta(days=30), max_date
    elif preset == "90d":
        start, end = max_date - timedelta(days=90), max_date
    elif preset == "1y":
        start, end = max_date - timedelta(days=365), max_date
    elif start_str and end_str:
        start = datetime.strptime(start_str, "%Y-%m-%d").date()
        end = datetime.strptime(end_str, "%Y-%m-%d").date()
        if end > max_date:
            end = max_date
        if start > end:
            start = end - timedelta(days=30)
    else:
        start, end = max_date - timedelta(days=30), max_date

    # --- candles ---
    qs = Candle.objects.filter(
        symbol=symbol,
        date__range=(start, end)
    ).order_by("date")

    # fallback ако нема data
    if not qs.exists():
        rows = list(
            reversed(
                Candle.objects.filter(symbol=symbol)
                .order_by("-date")[:30]
            )
        )
        start = rows[0].date
        end = rows[-1].date
    else:
        rows = list(qs)

    last = rows[-1] if rows else None

    labels = [c.date.strftime("%Y-%m-%d") for c in rows]
    closes = [float(c.close) for c in rows]
    volumes = [float(c.volume) for c in rows]
    quote_volumes = [float(c.quote_volume) for c in rows]

    # --- % CHANGE (WOW GRAPHIC) ---
    pct_changes = []
    if closes:
        base = closes[0]
        for c in closes:
            pct_changes.append(round(((c - base) / base) * 100, 2))

    return render(request, "detail.html", {
        "symbol": symbol,
        "rows": rows,
        "last": last,
        "labels": labels,
        "closes": closes,          # ако сакаш raw close
        "pct_changes": pct_changes,  # ОВА го користиш за график
        "volumes": volumes,
        "quote_volumes": quote_volumes,
        "start": start.strftime("%Y-%m-%d"),
        "end": end.strftime("%Y-%m-%d"),
    })



def live_price_api(request, symbol):
    symbol = symbol.upper()
    try:
        price = fetch_live_price(symbol)
        return JsonResponse({"symbol": symbol, "price": price})
    except Exception:
        return JsonResponse({"symbol": symbol, "price": None}, status=500)


# =========================
# FETCH DATA – PIPELINE
# =========================
@require_POST
def fetch_data_view(request):
    run_pipeline(limit_symbols=1000)  # DEMO
    return redirect("market:home")


# ------- technical analysis-----------

#def technical_analysis(request, symbol):
 #   result = build_technical_analysis(symbol)
  #  return render(request, "technical_analysis.html", result)

def technical_analysis(request, symbol):
    symbol = symbol.upper()
    result = get_ta_from_service(symbol)
    return render(request, "technical_analysis.html", result)

@require_GET
def candles_api(request, symbol):
    symbol = symbol.upper()
    days = int(request.GET.get("days", 2000))

    qs = Candle.objects.filter(symbol=symbol).order_by("-date")[:days]
    rows = list(reversed(qs))

    data = [{
        "date": c.date.strftime("%Y-%m-%d"),
        "open": float(c.open),
        "high": float(c.high),
        "low": float(c.low),
        "close": float(c.close),
        "volume": float(c.volume),
        "quote_volume": float(c.quote_volume),
    } for c in rows]

    return JsonResponse({"symbol": symbol, "candles": data})

def onchain_sentiment(request, symbol):
    symbol = symbol.upper()
    onchain = get_onchain_metrics(symbol, days=30)

    sentiment = get_sentiment_from_service()
    conclusion = combine_onchain_and_sentiment(onchain, sentiment)

    return render(request, "onchain_sentiment.html", {
        "symbol": symbol,
        "onchain": onchain,
        "sentiment": sentiment,
        "conclusion": conclusion,
    })


def lstm_view(request, symbol):
    symbol = symbol.upper()


    lookback = int(request.GET.get("lookback", 30))
    tail_n = int(request.GET.get("tail", 1500))

    result = run_lstm(symbol=symbol, lookback=lookback, tail_n=tail_n)

    return render(request, "lstm.html", {
        "symbol": symbol,
        "result": result,
        "lookback": lookback,
        "tail_n": tail_n,
    })


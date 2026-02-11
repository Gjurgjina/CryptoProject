from django.urls import path
from . import views

app_name = "market"

urlpatterns = [
    path("", views.home, name="home"),
    path("detail/<str:symbol>/", views.detail, name="detail"),
    path("fetch-data/", views.fetch_data_view, name="fetch_data"),
    path("detail/<str:symbol>/ta/", views.technical_analysis, name="technical_analysis"),
    path("analysis/onchain-sentiment/<str:symbol>/", views.onchain_sentiment, name="onchain_sentiment"),
    path("lstm/<str:symbol>/", views.lstm_view, name="lstm"),
    path("live-price/<str:symbol>/", views.live_price_api, name="live_price_api"),
    path("api/candles/<str:symbol>/", views.candles_api),

]

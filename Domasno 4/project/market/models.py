from django.db import models

# Create your models here.
from django.db import models

class MarketSymbol(models.Model):
    symbol = models.CharField(max_length=20, unique=True, db_index=True)
    quote_volume = models.FloatField(default=0)

    def __str__(self):
        return self.symbol


class Candle(models.Model):
    symbol = models.CharField(max_length=20, db_index=True)  # BTCUSDT
    date = models.DateField(db_index=True)

    open = models.FloatField()
    high = models.FloatField()
    low = models.FloatField()
    close = models.FloatField()
    volume = models.FloatField()
    quote_volume = models.FloatField(default=0)

    class Meta:
        unique_together = ("symbol", "date")
        ordering = ["symbol", "date"]
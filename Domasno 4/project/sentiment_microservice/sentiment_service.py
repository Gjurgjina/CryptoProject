import feedparser
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

RSS_FEEDS = [
    "https://feeds.feedburner.com/CoinDesk",
    "https://cointelegraph.com/rss",
]

analyzer = SentimentIntensityAnalyzer()

def fetch_news(limit=10):
    articles = []
    for url in RSS_FEEDS:
        feed = feedparser.parse(url)
        for entry in feed.entries[:limit]:
            text = f"{entry.title}. {getattr(entry, 'summary', '')}"
            articles.append(text)
    return articles


def analyze_sentiment():
    texts = fetch_news()
    results = []
    score_sum = 0

    for t in texts:
        score = analyzer.polarity_scores(t)["compound"]
        score_sum += score

        if score > 0.05:
            label = "positive"
        elif score < -0.05:
            label = "negative"
        else:
            label = "neutral"

        results.append({
            "text": t[:200] + "...",
            "sentiment": label,
            "score": round(score, 3)
        })

    avg = score_sum / len(results) if results else 0

    return {
        "average_score": round(avg, 3),
        "items": results
    }

import requests

def get_sentiment_from_service():
    try:
        r = requests.get("http://sentiment:5002/sentiment", timeout=5)
        return r.json()
    except Exception as e:
        return {
            "error": str(e),
            "average_score": 0,
            "items": []
        }

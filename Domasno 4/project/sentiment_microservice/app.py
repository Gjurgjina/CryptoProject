from flask import Flask, jsonify
from sentiment_service import analyze_sentiment

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({"status": "Sentiment service is running"})

@app.route("/sentiment", methods=["GET"])
def sentiment():
    return jsonify(analyze_sentiment())

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)

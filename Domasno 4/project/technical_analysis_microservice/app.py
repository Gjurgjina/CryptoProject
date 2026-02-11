from flask import Flask, jsonify, request
from techical_analysis_service import build_technical_analysis

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({"status": "Technical Analysis service is running"})

@app.route("/ta/<symbol>", methods=["GET"])
def ta(symbol):
    days = int(request.args.get("days", 2000))
    return jsonify(build_technical_analysis(symbol, days=days))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5004)

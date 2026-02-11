def combine_onchain_and_sentiment(onchain, sentiment):
    s = sentiment["average_score"]
    nvt = onchain["latest"].get("nvt")

    if s > 0.1 and nvt and nvt < 2:
        return "Bullish: positive sentiment + healthy on-chain activity"

    if s < -0.1 and nvt and nvt > 4:
        return "Bearish: negative sentiment + overheated network"

    return "Neutral: mixed signals from sentiment and on-chain data"

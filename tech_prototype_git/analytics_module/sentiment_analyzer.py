import requests
from textblob import TextBlob
import random

NEWS_API_KEY = " 0f14941a267d4decb005db763bb9cfc8"
NEWS_URL = "https://newsapi.org/v2/everything"


def fetch_crypto_news(symbol):
    mock_news = [
        f"{symbol} prices are soaring as institutional interest grows.",
        f"Market analysts predict a bullish trend for {symbol} next week.",
        f"Regulatory concerns might affect {symbol}'s short-term growth.",
        f"New technology upgrade announced for {symbol} network.",
        f"Investors are cautious about {symbol} due to global inflation."
    ]

    if not NEWS_API_KEY or NEWS_API_KEY == " 0f14941a267d4decb005db763bb9cfc8 ":
        return random.sample(mock_news, 3)

    try:
        params = {
            'q': symbol,
            'language': 'en',
            'sortBy': 'publishedAt',
            'apiKey': NEWS_API_KEY,
            'pageSize': 5
        }
        response = requests.get(NEWS_URL, params=params)
        data = response.json()

        if data.get('status') == 'ok' and data.get('articles'):
            headlines = [article['title'] for article in data['articles']]
            return headlines
        else:
            return random.sample(mock_news, 3)

    except Exception as e:
        print(f"Error fetching news: {e}")
        return random.sample(mock_news, 3)

def analyze_sentiment(symbol):
    news_headlines = fetch_crypto_news(symbol)
    full_text = " ".join(news_headlines)

    blob = TextBlob(full_text)
    polarity = blob.sentiment.polarity
    subjectivity = blob.sentiment.subjectivity

    if polarity > 0.05:
        sentiment_label = "POSITIVE"
        color_class = "text-success"
    elif polarity < -0.05:
        sentiment_label = "NEGATIVE"
        color_class = "text-danger"
    else:
        sentiment_label = "NEUTRAL"
        color_class = "text-warning"
    return {
        'score': round(polarity, 3),
        'subjectivity': round(subjectivity, 3),
        'label': sentiment_label,
        'color': color_class,
        'headlines': news_headlines
    }

if __name__ == "__main__":
    print("\n--- Sentiment Analysis Example (Bitcoin) ---")
    results = analyze_sentiment("Bitcoin")
    print(f"Overall Sentiment: {results['label']}")
    print(f"Score: {results['score']}")
    print(f"Subjectivity: {results['subjectivity']}")
    print("News Headlines:")
    for headline in results['headlines']:
        print(f"- {headline}")
    print("--- End Sentiment Analysis Example ---")
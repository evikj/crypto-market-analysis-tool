FROM python:3.12-slim

WORKDIR /app

COPY . .

RUN pip install --no-cache-dir flask keras tensorflow numpy joblib scikit-learn flask_cors

EXPOSE 5001

CMD ["python", "main.py"]

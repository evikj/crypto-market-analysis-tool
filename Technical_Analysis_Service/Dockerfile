FROM python:3.12-slim

WORKDIR /app

COPY . .

RUN pip install --no-cache-dir flask pandas numpy ta

EXPOSE 5002

CMD ["python", "main.py"]

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps (cloudscraper pulls brotli; BigQuery pulls grpcio)
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip \
 && pip install -r requirements.txt

COPY . .

EXPOSE 8080

# Cloud Run / local run
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]

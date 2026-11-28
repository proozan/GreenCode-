# ECO_ROUTE Backend — Production Dockerfile
# Hugging Face Spaces (varsayılan port 7860) ve Oracle Cloud Always Free uyumlu
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=7860

WORKDIR /code

# Sistem bağımlılıkları
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces root olmayan kullanıcı (uid=1000) gereksinimi
RUN useradd -m -u 1000 appuser

COPY requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /code/requirements.txt

COPY --chown=appuser:appuser app /code/app

USER appuser

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]

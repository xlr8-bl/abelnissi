# AgriMarket Recommendation API — Docker image
# Phase 3 | Author: AJEICHEK ABEL NISSI (CT23A010)

FROM python:3.11-slim

WORKDIR /app

# System dependencies (minimal)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
 && rm -rf /var/lib/apt/lists/*

# Install Python deps first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app.py .
COPY recommender_service.py .

# Copy model artifacts (built by Phase 2)
COPY models/ ./models/
COPY data/   ./data/

# Non-root user
RUN useradd -m appuser && chown -R appuser /app
USER appuser

EXPOSE 5002

# Health check — Docker will restart the container if this fails
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:5002/health')"

# gunicorn: 2 workers (lightweight — model is in-process)
CMD ["gunicorn", "--bind", "0.0.0.0:5002", "--workers", "2", \
     "--timeout", "30", "--access-logfile", "-", "app:app"]

# AgriMarket Tracking API — Docker image
# Phase 1 | Author: AJEICHEK ABEL NISSI (CT23A010)

FROM python:3.11-slim

WORKDIR /app

# Install dependencies first (layer cache)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app code
COPY app.py .
COPY agri-tracker.js ./static/

# Non-root user for security
RUN useradd -m appuser
USER appuser

EXPOSE 5001

# Use gunicorn in production (4 workers)
CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "4", "app:app"]

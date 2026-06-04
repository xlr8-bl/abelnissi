# Phase 3 — Recommendation API
**AgriMarket Recommendation Feature**
Author: AJEICHEK ABEL NISSI | CT23A010

## What this phase builds

A Flask microservice that loads the Phase 2 trained model and serves
personalised product recommendations over HTTP. It connects the machine
learning model to the outside world, ready to be called by the Phase 4
frontend widget.

## File structure

```
phase3_api/
├── app.py                   # Flask routes
├── recommender_service.py   # Model loader + scoring + cache
├── requirements.txt
├── Dockerfile
├── data/
│   ├── products.json        # Full product catalogue with metadata
│   └── idx_to_product.json  # Model index → Agromarket product ID
├── models/                  # Copied from Phase 2 output
│   ├── user_factors.npy     #   (or recommender.tflite if TF installed)
│   └── item_factors.npy
└── tests/
    └── test_api.py          # 20 unit + integration tests
```

## Setup (local)

```bash
# 1. Copy Phase 2 model artifacts (if not already present)
cp ../phase2_model/models/user_factors.npy models/
cp ../phase2_model/models/item_factors.npy models/
cp ../phase2_model/data/idx_to_product.json data/

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the server
python app.py
# → Listening on http://localhost:5002

# 4. Test it
curl "http://localhost:5002/health"
curl "http://localhost:5002/api/v1/recommendations?session_id=test123&top_k=5"
curl "http://localhost:5002/api/v1/recommendations?session_id=test123&viewed=2022,2026&top_k=5"

# 5. Run tests
pytest tests/ -v
```

## Setup (Docker)

```bash
# Build
docker build -t agrimarket-api .

# Run
docker run -d \
  --name agrimarket-api \
  -p 5002:5002 \
  agrimarket-api

# Verify
curl http://localhost:5002/health
```

## API Reference

### GET /health
Returns server status and model info.

```json
{
  "status": "ok",
  "model": "numpy",
  "n_users": 500,
  "n_products": 20,
  "timestamp": "2025-08-01T10:00:00Z"
}
```

### GET /api/v1/recommendations
Returns personalised product recommendations.

| Parameter  | Required | Description |
|------------|----------|-------------|
| session_id | ✅       | Browser session cookie |
| user_idx   | ❌       | Integer — known user row in model |
| viewed     | ❌       | Comma-separated product IDs seen this session |
| exclude    | ❌       | Comma-separated product IDs to suppress |
| top_k      | ❌       | Number of results (default 5, max 10) |

```json
{
  "session_id": "s_abc123",
  "count": 5,
  "recommendations": [
    {
      "id": "2014",
      "title": "Tomate fraîche à vendre",
      "title_en": "Fresh tomatoes for sale",
      "category": "fruitsetlegumes",
      "category_label": "Fruits & Vegetables",
      "url": "https://www.agromarket.cm/en/...",
      "image_url": "https://...",
      "score": 0.8412
    }
  ]
}
```

### GET /api/v1/recommendations/popular
Fallback: globally popular products (no session needed).

### POST /api/v1/recommendations/feedback
Record thumbs-up/down signal for model improvement.

```json
{ "session_id": "s_abc123", "product_id": "2022", "signal": "positive" }
```

## Architecture decisions

**Why in-process model loading?** The SVD model is tiny (~50 KB as numpy arrays).
Loading it into the Flask process avoids network latency and keeps the service
self-contained — ideal for a single-server Cameroon deployment.

**Why an LRU cache with TTL?** A user refreshing the Agromarket homepage
multiple times in a session should get the same recommendations instantly.
The 5-minute TTL ensures the widget stays fresh without hammering the model.

**Cold-start fallback chain:**
1. Known user index → full personalised scoring
2. Session viewed products → projection-based scoring
3. No context → globally popular products

## Next step → Phase 4

The frontend widget in Phase 4 calls this API using:
```
GET /api/v1/recommendations?session_id={cookie}&viewed={productIds}&top_k=5
```

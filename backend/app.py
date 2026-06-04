"""
AgriMarket Recommendation Feature
Phase 3: Recommendation API (Flask)
Author: AJEICHEK ABEL NISSI (CT23A010)

Endpoints:
  GET  /health                           Health check
  GET  /api/v1/recommendations           Get personalised suggestions
  POST /api/v1/recommendations/feedback  Record a thumbs-up/down signal
  GET  /api/v1/recommendations/popular   Fallback: most popular products

Run locally:
  pip install -r requirements.txt
  python app.py
"""

import os
import logging
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv

from recommender_service import RecommenderService

load_dotenv()

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger(__name__)

app = Flask(__name__)

# CORS origins are configurable via the ALLOWED_ORIGINS env var (comma-separated)
# so the deployed Vercel frontend can reach the Railway backend without code
# changes. Falls back to local-dev defaults. Set ALLOWED_ORIGINS="*" to allow any.
_default_origins = (
    "https://www.agromarket.cm,"
    "http://localhost:3000,"
    "http://localhost:5173,"
    "http://127.0.0.1:5500"   # live-server for local widget testing
)
_origins_env = os.getenv("ALLOWED_ORIGINS", _default_origins).strip()
ALLOWED_ORIGINS = "*" if _origins_env == "*" else [
    o.strip() for o in _origins_env.split(",") if o.strip()
]
CORS(app, origins=ALLOWED_ORIGINS)

# Load model once at startup — not on every request
MODELS_DIR = os.getenv("MODELS_DIR", "models")
DATA_DIR   = os.getenv("DATA_DIR",   "data")

log.info("Loading recommendation model...")
svc = RecommenderService(models_dir=MODELS_DIR, data_dir=DATA_DIR)
log.info(f"Model ready — {svc.model.mode} backend, "
         f"{svc.model.n_users} users × {svc.model.n_products} products")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def parse_list_param(value: str) -> list:
    """Parse comma-separated query param → list of strings."""
    if not value:
        return []
    return [v.strip() for v in value.split(",") if v.strip()]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def index():
    """Root route — lists the available endpoints (handy after deploy)."""
    return jsonify({
        "service": "AgriMarket Recommendation API",
        "status":  "running",
        "endpoints": {
            "health":          "GET /health",
            "recommendations": "GET /api/v1/recommendations?session_id=&viewed=&top_k=",
            "popular":         "GET /api/v1/recommendations/popular?top_k=",
            "feedback":        "POST /api/v1/recommendations/feedback",
        },
    })


@app.route("/health", methods=["GET"])
def health():
    """
    Health check used by Docker, Railway, Jenkins, and load balancers.

    Response:
      { "status": "ok", "model": "numpy", "timestamp": "..." }
    """
    return jsonify({
        "status":    "ok",
        "model":     svc.model.mode,
        "n_users":   svc.model.n_users,
        "n_products": svc.model.n_products,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })


@app.route("/api/v1/recommendations", methods=["GET"])
def get_recommendations():
    """
    Return personalised product recommendations.

    Query parameters:
      session_id   (required) — browser session cookie value
      user_idx     (optional) — integer row index for known users
      viewed       (optional) — comma-separated Agromarket product IDs seen this session
      exclude      (optional) — comma-separated product IDs to suppress
      top_k        (optional) — number of results (default 5, max 10)

    Example:
      GET /api/v1/recommendations
          ?session_id=s_abc123
          &viewed=2022,2026
          &top_k=5

    Response:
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
          },
          ...
        ]
      }
    """
    session_id = request.args.get("session_id", "").strip()
    if not session_id:
        return jsonify({"error": "session_id is required"}), 400

    # user_idx: integer if provided, else None (cold start)
    user_idx = None
    raw_user_idx = request.args.get("user_idx", "").strip()
    if raw_user_idx.isdigit():
        user_idx = int(raw_user_idx)

    viewed          = parse_list_param(request.args.get("viewed", ""))
    exclude         = parse_list_param(request.args.get("exclude", ""))
    top_k_raw       = request.args.get("top_k", "5")
    top_k           = min(int(top_k_raw) if top_k_raw.isdigit() else 5, 10)

    try:
        recs = svc.recommend(
            session_id=session_id,
            user_idx=user_idx,
            viewed_product_ids=viewed,
            top_k=top_k,
            exclude_product_ids=exclude,
        )
        log.info(f"recommendations session={session_id} user_idx={user_idx} "
                 f"viewed={viewed} returned={len(recs)}")

        return jsonify({
            "session_id":      session_id,
            "count":           len(recs),
            "recommendations": recs,
        })

    except Exception as e:
        log.exception("Error generating recommendations")
        return jsonify({"error": "Internal server error", "detail": str(e)}), 500


@app.route("/api/v1/recommendations/feedback", methods=["POST"])
def post_feedback():
    """
    Record explicit user feedback on a recommendation (thumbs up/down).
    Stored for future model re-training in Phase 5.

    Body:
      {
        "session_id": "s_abc123",
        "product_id": "2022",
        "signal":     "positive" | "negative"
      }
    """
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id", "").strip()
    product_id = data.get("product_id", "").strip()
    signal     = data.get("signal", "").strip()

    if not session_id or not product_id:
        return jsonify({"error": "session_id and product_id are required"}), 400
    if signal not in ("positive", "negative"):
        return jsonify({"error": "signal must be 'positive' or 'negative'"}), 400

    # Invalidate cache so next request re-scores with updated context
    if signal == "negative":
        svc.invalidate_cache(session_id)

    # In production: persist to DB via Phase 1 event API
    # For now: log for offline analysis
    log.info(f"feedback session={session_id} product={product_id} signal={signal}")

    return jsonify({"success": True, "session_id": session_id,
                    "product_id": product_id, "signal": signal}), 201


@app.route("/api/v1/recommendations/popular", methods=["GET"])
def get_popular():
    """
    Fallback endpoint: returns globally popular products.
    Used when a session has no history and no viewed products.

    Query params:
      top_k  (optional, default 5, max 10)
    """
    top_k = min(int(request.args.get("top_k", "5") or "5"), 10)
    recs  = svc.recommend(
        session_id="__popular__",
        user_idx=None,
        viewed_product_ids=[],
        top_k=top_k,
    )
    return jsonify({"count": len(recs), "recommendations": recs})


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(405)
def method_not_allowed(e):
    return jsonify({"error": "Method not allowed"}), 405


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port  = int(os.getenv("PORT", 5002))
    debug = os.getenv("FLASK_ENV", "production") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)

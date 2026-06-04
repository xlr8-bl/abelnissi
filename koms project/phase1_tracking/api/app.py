"""
AgriMarket Recommendation Feature
Phase 1: Event Tracking API
Author: AJEICHEK ABEL NISSI (CT23A010)

Run with:
    pip install flask flask-cors mysql-connector-python python-dotenv
    python app.py
"""

import hashlib
import os
import uuid
from datetime import datetime

import mysql.connector
from flask import Flask, jsonify, request
from flask_cors import CORS
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

# Allow requests from Agromarket's domain
CORS(app, origins=[
    "https://www.agromarket.cm",
    "http://localhost:3000"    # For local testing
])

# ---------------------------------------------------------------------------
# Database connection
# ---------------------------------------------------------------------------

def get_db():
    """Return a live MySQL connection using env variables."""
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "agromarket"),
        autocommit=True
    )

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

VALID_EVENT_TYPES = {
    "product_view",
    "category_view",
    "search",
    "contact_seller",
    "ad_click"
}

def hash_ip(ip: str) -> str:
    """One-way hash the IP address for privacy compliance."""
    return hashlib.sha256(ip.encode()).hexdigest()

def get_or_create_session(request) -> str:
    """
    Read session ID from cookie, or generate a new one.
    In production, set this cookie from the server side.
    """
    return request.cookies.get("agri_session") or str(uuid.uuid4())

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/health", methods=["GET"])
def health():
    """Simple health check for Docker / Jenkins."""
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


@app.route("/api/v1/events", methods=["POST"])
def track_event():
    """
    Record a user interaction event.

    Expected JSON body:
    {
        "event_type": "product_view",       # required
        "session_id": "abc123",             # required (from cookie)
        "user_id": 42,                      # optional (logged-in users)
        "product_id": "2022",               # optional (Agromarket's ad ID)
        "category": "fruitsetlegumes",      # optional
        "search_query": "tomate",           # optional
        "page_url": "https://...",          # optional
        "referrer": "https://..."           # optional
    }

    Returns:
    {
        "success": true,
        "event_id": 1234
    }
    """
    data = request.get_json(silent=True)
    if not data:
        return jsonify({"error": "JSON body required"}), 400

    # Validate event type
    event_type = data.get("event_type")
    if event_type not in VALID_EVENT_TYPES:
        return jsonify({
            "error": f"Invalid event_type. Must be one of: {sorted(VALID_EVENT_TYPES)}"
        }), 400

    session_id = data.get("session_id") or get_or_create_session(request)

    # Resolve product: look up by Agromarket's external_id (the number in the URL)
    product_db_id = None
    external_product_id = data.get("product_id")
    if external_product_id:
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute(
                "SELECT id FROM agri_products WHERE external_id = %s",
                (str(external_product_id),)
            )
            row = cur.fetchone()
            product_db_id = row[0] if row else None
            cur.close()
            conn.close()
        except Exception:
            pass  # Non-critical — still log the event

    # Insert event
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO user_events
                (session_id, user_id, event_type, product_id, category,
                 search_query, page_url, referrer, user_agent, ip_hash)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            session_id,
            data.get("user_id"),
            event_type,
            product_db_id,
            data.get("category"),
            data.get("search_query"),
            data.get("page_url"),
            data.get("referrer"),
            request.headers.get("User-Agent", "")[:500],
            hash_ip(request.remote_addr or "")
        ))
        event_id = cur.lastrowid
        cur.close()
        conn.close()
        return jsonify({"success": True, "event_id": event_id}), 201

    except mysql.connector.Error as e:
        app.logger.error(f"DB error: {e}")
        return jsonify({"error": "Database error"}), 500


@app.route("/api/v1/events/batch", methods=["POST"])
def track_batch():
    """
    Record multiple events at once (useful for buffered front-end tracking).

    Body: { "events": [ {...}, {...} ] }
    """
    data = request.get_json(silent=True) or {}
    events = data.get("events", [])
    if not events:
        return jsonify({"error": "No events provided"}), 400

    results = []
    for ev in events[:50]:  # cap at 50 per batch
        # Re-use single event logic via internal call
        with app.test_request_context(
            "/api/v1/events",
            method="POST",
            json=ev,
            headers=dict(request.headers)
        ):
            resp = track_event()
            results.append(resp[0].get_json())

    return jsonify({"results": results, "count": len(results)}), 200


@app.route("/api/v1/events/summary", methods=["GET"])
def event_summary():
    """
    Quick summary of tracked data — useful for debugging and demo.
    Protected by a simple token in production (add auth middleware).
    """
    try:
        conn = get_db()
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT
                event_type,
                COUNT(*) AS count,
                COUNT(DISTINCT session_id) AS unique_sessions,
                MAX(created_at) AS last_event
            FROM user_events
            GROUP BY event_type
            ORDER BY count DESC
        """)
        rows = cur.fetchall()
        cur.close()
        conn.close()
        return jsonify({"summary": rows})
    except mysql.connector.Error as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5001))
    debug = os.getenv("FLASK_ENV", "production") == "development"
    app.run(host="0.0.0.0", port=port, debug=debug)

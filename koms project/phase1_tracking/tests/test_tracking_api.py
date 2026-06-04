"""
AgriMarket Recommendation Feature
Phase 1: Unit Tests for Tracking API
Author: AJEICHEK ABEL NISSI (CT23A010)

Run with:
    pip install pytest
    pytest tests/ -v
"""

import json
import pytest

# We import the app in test mode (no real DB needed for unit tests)
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../api"))

# -------------------------------------------------------------------------
# Fixtures
# -------------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    """
    Create a test client with DB calls mocked out.
    We patch get_db so tests don't need a real MySQL server.
    """
    from unittest.mock import MagicMock, patch

    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = None
    mock_cursor.lastrowid = 42

    mock_conn = MagicMock()
    mock_conn.cursor.return_value = mock_cursor

    with patch("app.get_db", return_value=mock_conn):
        from app import app
        app.config["TESTING"] = True
        with app.test_client() as c:
            yield c


# -------------------------------------------------------------------------
# Health check
# -------------------------------------------------------------------------

def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert "timestamp" in data


# -------------------------------------------------------------------------
# POST /api/v1/events — valid events
# -------------------------------------------------------------------------

VALID_EVENT_TYPES = [
    "product_view",
    "category_view",
    "search",
    "contact_seller",
    "ad_click"
]

@pytest.mark.parametrize("event_type", VALID_EVENT_TYPES)
def test_valid_event_types(client, event_type):
    payload = {
        "event_type": event_type,
        "session_id": "test-session-abc"
    }
    resp = client.post(
        "/api/v1/events",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert resp.status_code == 201
    data = resp.get_json()
    assert data["success"] is True
    assert "event_id" in data


def test_event_with_product_id(client):
    payload = {
        "event_type": "product_view",
        "session_id": "test-session-abc",
        "product_id": "2022",
        "category": "fruitsetlegumes",
        "page_url": "https://www.agromarket.cm/en/fruitsetlegumes/mangues-a-vendre-2022.html"
    }
    resp = client.post(
        "/api/v1/events",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert resp.status_code == 201


def test_event_with_search(client):
    payload = {
        "event_type": "search",
        "session_id": "test-session-xyz",
        "search_query": "tomate fraiche"
    }
    resp = client.post(
        "/api/v1/events",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert resp.status_code == 201


# -------------------------------------------------------------------------
# POST /api/v1/events — invalid inputs
# -------------------------------------------------------------------------

def test_invalid_event_type(client):
    payload = {
        "event_type": "buy_product",   # not in valid list
        "session_id": "test-session"
    }
    resp = client.post(
        "/api/v1/events",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert resp.status_code == 400
    assert "Invalid event_type" in resp.get_json()["error"]


def test_missing_event_type(client):
    payload = {"session_id": "test-session"}
    resp = client.post(
        "/api/v1/events",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert resp.status_code == 400


def test_empty_body(client):
    resp = client.post(
        "/api/v1/events",
        data="",
        content_type="application/json"
    )
    assert resp.status_code == 400


# -------------------------------------------------------------------------
# POST /api/v1/events/batch
# -------------------------------------------------------------------------

def test_batch_events(client):
    payload = {
        "events": [
            {"event_type": "product_view", "session_id": "s1", "product_id": "2022"},
            {"event_type": "category_view", "session_id": "s1", "category": "fruitsetlegumes"}
        ]
    }
    resp = client.post(
        "/api/v1/events/batch",
        data=json.dumps(payload),
        content_type="application/json"
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] == 2


def test_batch_empty(client):
    resp = client.post(
        "/api/v1/events/batch",
        data=json.dumps({"events": []}),
        content_type="application/json"
    )
    assert resp.status_code == 400

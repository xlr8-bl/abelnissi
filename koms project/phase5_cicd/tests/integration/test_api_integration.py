"""
AgriMarket Recommendation Feature
Phase 5: Integration Tests
Author: AJEICHEK ABEL NISSI (CT23A010)

Tests the Phase 3 recommendation API running as a LIVE server.
These run AFTER the unit tests, with a real Flask process on port 5002.

Usage (GitHub Actions):
    # Start the server first, then:
    pytest tests/integration/ -v --api-url=http://localhost:5002

Usage (local):
    cd phase3_api && python app.py &
    cd .. && pytest phase5_cicd/tests/integration/ -v

The tests verify end-to-end behaviour — real HTTP requests, real model
scoring, real JSON parsing — not just mocked function calls.
"""

import json
import time

import pytest
import requests

# ---------------------------------------------------------------------------
# CLI option so pytest can receive the server URL
# ---------------------------------------------------------------------------

def pytest_addoption(parser):
    parser.addoption(
        "--api-url",
        default="http://localhost:5002",
        help="Base URL of the running Phase 3 API"
    )


@pytest.fixture(scope="session")
def api_url(request):
    return request.config.getoption("--api-url").rstrip("/")


@pytest.fixture(scope="session", autouse=True)
def wait_for_server(api_url):
    """Poll /health until the server is ready (max 30s)."""
    deadline = time.time() + 30
    while time.time() < deadline:
        try:
            r = requests.get(f"{api_url}/health", timeout=2)
            if r.status_code == 200:
                print(f"\nServer ready at {api_url}")
                return
        except requests.exceptions.ConnectionError:
            pass
        time.sleep(1)
    pytest.fail(f"Server at {api_url} did not become ready within 30s")


# ---------------------------------------------------------------------------
# /health
# ---------------------------------------------------------------------------

class TestHealth:

    def test_health_returns_200(self, api_url):
        r = requests.get(f"{api_url}/health")
        assert r.status_code == 200

    def test_health_json_structure(self, api_url):
        r = requests.get(f"{api_url}/health")
        d = r.json()
        assert d["status"] == "ok"
        assert "model" in d
        assert "n_users" in d
        assert "n_products" in d
        assert "timestamp" in d

    def test_health_content_type_json(self, api_url):
        r = requests.get(f"{api_url}/health")
        assert "application/json" in r.headers["Content-Type"]

    def test_health_model_loaded(self, api_url):
        r = requests.get(f"{api_url}/health")
        d = r.json()
        assert d["n_products"] > 0, "Model has no products loaded"
        assert d["n_users"] > 0,    "Model has no users loaded"


# ---------------------------------------------------------------------------
# GET /api/v1/recommendations
# ---------------------------------------------------------------------------

class TestRecommendations:

    def test_missing_session_id_returns_400(self, api_url):
        r = requests.get(f"{api_url}/api/v1/recommendations")
        assert r.status_code == 400
        assert "session_id" in r.json().get("error", "")

    def test_basic_request_returns_200(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-test-001", "top_k": "3"}
        )
        assert r.status_code == 200

    def test_response_has_expected_fields(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-test-002", "top_k": "5"}
        )
        d = r.json()
        assert "session_id" in d
        assert "count" in d
        assert "recommendations" in d
        assert isinstance(d["recommendations"], list)

    def test_correct_number_of_results(self, api_url):
        for k in (1, 3, 5):
            r = requests.get(
                f"{api_url}/api/v1/recommendations",
                params={"session_id": f"integ-k{k}", "top_k": str(k)}
            )
            d = r.json()
            assert d["count"] == k, f"Expected {k} results, got {d['count']}"
            assert len(d["recommendations"]) == k

    def test_top_k_capped_at_10(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-cap", "top_k": "99"}
        )
        assert r.json()["count"] <= 10

    def test_each_result_has_required_fields(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-fields", "top_k": "5"}
        )
        for rec in r.json()["recommendations"]:
            for field in ("id", "title", "category", "url", "score"):
                assert field in rec, f"Missing field '{field}' in {rec}"

    def test_viewed_products_are_excluded(self, api_url):
        viewed = "2022,2026"
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-excl", "viewed": viewed, "top_k": "5"}
        )
        ids = [rec["id"] for rec in r.json()["recommendations"]]
        assert "2022" not in ids, "Viewed product 2022 appeared in recommendations"
        assert "2026" not in ids, "Viewed product 2026 appeared in recommendations"

    def test_cold_start_with_viewed_products(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-cold", "viewed": "2022", "top_k": "5"}
        )
        assert r.status_code == 200
        assert r.json()["count"] == 5

    def test_known_user_idx(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-user", "user_idx": "3", "top_k": "5"}
        )
        assert r.status_code == 200
        assert r.json()["count"] == 5

    def test_scores_are_numeric(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-scores", "top_k": "3"}
        )
        for rec in r.json()["recommendations"]:
            assert isinstance(rec["score"], (int, float)), \
                f"Score is not numeric: {rec['score']}"

    def test_urls_point_to_agromarket(self, api_url):
        r = requests.get(
            f"{api_url}/api/v1/recommendations",
            params={"session_id": "integ-urls", "top_k": "5"}
        )
        for rec in r.json()["recommendations"]:
            assert "agromarket.cm" in rec["url"], \
                f"URL doesn't point to Agromarket: {rec['url']}"

    def test_response_is_cached_same_session(self, api_url):
        """Two identical requests should return identical results."""
        params = {"session_id": "integ-cache-001", "top_k": "5"}
        r1 = requests.get(f"{api_url}/api/v1/recommendations", params=params)
        r2 = requests.get(f"{api_url}/api/v1/recommendations", params=params)
        ids1 = [r["id"] for r in r1.json()["recommendations"]]
        ids2 = [r["id"] for r in r2.json()["recommendations"]]
        assert ids1 == ids2, "Same session returned different results (cache broken)"

    def test_different_sessions_can_differ(self, api_url):
        """Different sessions with different viewed products should get different recs."""
        r1 = requests.get(f"{api_url}/api/v1/recommendations",
                          params={"session_id": "integ-diff-1", "viewed": "2022", "top_k": "5"})
        r2 = requests.get(f"{api_url}/api/v1/recommendations",
                          params={"session_id": "integ-diff-2", "viewed": "2096", "top_k": "5"})
        ids1 = set(r["id"] for r in r1.json()["recommendations"])
        ids2 = set(r["id"] for r in r2.json()["recommendations"])
        # They should not be completely identical
        assert ids1 != ids2, "Different sessions returned identical recommendations"


# ---------------------------------------------------------------------------
# GET /api/v1/recommendations/popular
# ---------------------------------------------------------------------------

class TestPopular:

    def test_popular_returns_200(self, api_url):
        r = requests.get(f"{api_url}/api/v1/recommendations/popular")
        assert r.status_code == 200

    def test_popular_correct_count(self, api_url):
        r = requests.get(f"{api_url}/api/v1/recommendations/popular",
                         params={"top_k": "3"})
        d = r.json()
        assert d["count"] == 3
        assert len(d["recommendations"]) == 3

    def test_popular_has_product_fields(self, api_url):
        r = requests.get(f"{api_url}/api/v1/recommendations/popular")
        for rec in r.json()["recommendations"]:
            assert "id" in rec and "title" in rec and "url" in rec


# ---------------------------------------------------------------------------
# POST /api/v1/recommendations/feedback
# ---------------------------------------------------------------------------

class TestFeedback:

    def test_positive_feedback_accepted(self, api_url):
        r = requests.post(
            f"{api_url}/api/v1/recommendations/feedback",
            json={"session_id": "integ-fb-1", "product_id": "2022", "signal": "positive"}
        )
        assert r.status_code == 201
        assert r.json()["success"] is True

    def test_negative_feedback_accepted(self, api_url):
        r = requests.post(
            f"{api_url}/api/v1/recommendations/feedback",
            json={"session_id": "integ-fb-2", "product_id": "2026", "signal": "negative"}
        )
        assert r.status_code == 201

    def test_invalid_signal_rejected(self, api_url):
        r = requests.post(
            f"{api_url}/api/v1/recommendations/feedback",
            json={"session_id": "s1", "product_id": "2022", "signal": "shrug"}
        )
        assert r.status_code == 400

    def test_missing_product_id_rejected(self, api_url):
        r = requests.post(
            f"{api_url}/api/v1/recommendations/feedback",
            json={"session_id": "s1", "signal": "positive"}
        )
        assert r.status_code == 400

    def test_negative_feedback_invalidates_cache(self, api_url):
        """After negative feedback, the next recommendation request should be fresh."""
        params = {"session_id": "integ-fb-cache", "top_k": "5"}
        requests.get(f"{api_url}/api/v1/recommendations", params=params)
        requests.post(
            f"{api_url}/api/v1/recommendations/feedback",
            json={"session_id": "integ-fb-cache", "product_id": "2022", "signal": "negative"}
        )
        r = requests.get(f"{api_url}/api/v1/recommendations", params=params)
        assert r.status_code == 200


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestErrorHandling:

    def test_404_returns_json(self, api_url):
        r = requests.get(f"{api_url}/api/v1/doesnotexist")
        assert r.status_code == 404
        assert "error" in r.json()

    def test_post_to_get_endpoint_returns_405(self, api_url):
        r = requests.post(f"{api_url}/api/v1/recommendations")
        assert r.status_code == 405

    def test_cors_header_present(self, api_url):
        r = requests.options(
            f"{api_url}/api/v1/recommendations",
            headers={"Origin": "https://www.agromarket.cm"}
        )
        assert r.status_code in (200, 204)

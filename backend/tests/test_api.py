"""
AgriMarket Recommendation Feature
Phase 3: Tests — API + Service Layer
Author: AJEICHEK ABEL NISSI (CT23A010)

Run:
    pytest tests/ -v
"""

import json
import sys
import os
import numpy as np
import pytest

# Make imports work from any working directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ---------------------------------------------------------------------------
# TTLCache unit tests
# ---------------------------------------------------------------------------

from recommender_service import TTLCache
import time

class TestTTLCache:

    def test_set_and_get(self):
        cache = TTLCache(maxsize=10, ttl_seconds=60)
        cache.set("k1", [1, 2, 3])
        assert cache.get("k1") == [1, 2, 3]

    def test_miss_returns_none(self):
        cache = TTLCache()
        assert cache.get("nonexistent") is None

    def test_expiry(self):
        cache = TTLCache(maxsize=10, ttl_seconds=0)  # expires immediately
        cache.set("k1", "value")
        time.sleep(0.01)
        assert cache.get("k1") is None

    def test_maxsize_evicts_oldest(self):
        cache = TTLCache(maxsize=2, ttl_seconds=60)
        cache.set("a", 1)
        cache.set("b", 2)
        cache.set("c", 3)   # should evict "a"
        assert cache.get("a") is None
        assert cache.get("b") == 2
        assert cache.get("c") == 3

    def test_invalidate(self):
        cache = TTLCache()
        cache.set("k1", "x")
        cache.invalidate("k1")
        assert cache.get("k1") is None


# ---------------------------------------------------------------------------
# ProductCatalogue unit tests
# ---------------------------------------------------------------------------

from recommender_service import ProductCatalogue

class TestProductCatalogue:

    @pytest.fixture
    def catalogue(self):
        return ProductCatalogue(data_dir=os.path.join(os.path.dirname(__file__), "../data"))

    def test_get_by_product_id(self, catalogue):
        p = catalogue.get_by_product_id("2022")
        assert p is not None
        assert p["title"] == "Mangues à vendre"
        assert p["category"] == "fruitsetlegumes"

    def test_get_by_idx(self, catalogue):
        p = catalogue.get_by_idx(0)
        assert p is not None
        assert p["id"] == "2022"

    def test_product_id_to_idx(self, catalogue):
        idx = catalogue.product_id_to_idx("2022")
        assert isinstance(idx, int)
        assert idx == 0

    def test_missing_product_returns_none(self, catalogue):
        assert catalogue.get_by_product_id("9999") is None

    def test_all_products_have_required_fields(self, catalogue):
        for idx in range(20):
            p = catalogue.get_by_idx(idx)
            assert p is not None, f"Missing product at idx {idx}"
            for field in ("id", "title", "category", "url"):
                assert field in p, f"Product {idx} missing field '{field}'"


# ---------------------------------------------------------------------------
# RecommenderService unit tests (with mocked model)
# ---------------------------------------------------------------------------

from recommender_service import RecommenderService, ModelLoader

class MockModelLoader:
    """Stand-in for ModelLoader that uses random weights — no file I/O needed."""
    mode       = "numpy"
    n_users    = 10
    n_products = 20

    def __init__(self):
        rng = np.random.default_rng(42)
        self.user_factors = rng.random((self.n_users, 5)).astype(np.float32)
        self.item_factors = rng.random((5, self.n_products)).astype(np.float32)

    def score_user(self, user_idx):
        return self.user_factors[user_idx] @ self.item_factors

    def score_cold_start(self, viewed_indices):
        temp = np.zeros(self.n_products, dtype=np.float32)
        for i in viewed_indices:
            if 0 <= i < self.n_products:
                temp[i] = 1.0
        u = temp @ self.item_factors.T
        return u @ self.item_factors


@pytest.fixture
def svc():
    """RecommenderService with mocked model — no disk I/O for model."""
    data_dir = os.path.join(os.path.dirname(__file__), "../data")
    service  = RecommenderService.__new__(RecommenderService)
    from recommender_service import ProductCatalogue, TTLCache
    service.model     = MockModelLoader()
    service.catalogue = ProductCatalogue(data_dir=data_dir)
    service.cache     = TTLCache()
    return service


class TestRecommenderService:

    def test_recommend_returns_list(self, svc):
        recs = svc.recommend(session_id="test-sess", top_k=5)
        assert isinstance(recs, list)

    def test_recommend_correct_count(self, svc):
        recs = svc.recommend(session_id="s1", top_k=5)
        assert len(recs) == 5

    def test_recommend_top_k_respected(self, svc):
        for k in (1, 3, 5):
            recs = svc.recommend(session_id=f"s-{k}", top_k=k)
            assert len(recs) == k

    def test_recommend_result_has_required_fields(self, svc):
        recs = svc.recommend(session_id="s2", top_k=3)
        for r in recs:
            for field in ("id", "title", "category", "url", "score"):
                assert field in r, f"Missing field '{field}' in {r}"

    def test_recommend_excludes_viewed(self, svc):
        viewed = ["2022"]   # product idx 0
        recs   = svc.recommend(session_id="s3", viewed_product_ids=viewed, top_k=5)
        ids    = [r["id"] for r in recs]
        assert "2022" not in ids

    def test_recommend_known_user(self, svc):
        recs = svc.recommend(session_id="s4", user_idx=3, top_k=5)
        assert len(recs) == 5

    def test_recommend_cold_start(self, svc):
        recs = svc.recommend(session_id="s5", viewed_product_ids=["2022", "2026"], top_k=5)
        assert len(recs) == 5

    def test_recommend_result_cached(self, svc):
        svc.recommend(session_id="s6", top_k=5)
        cached = svc.cache.get("s6:5")
        assert cached is not None

    def test_invalidate_cache(self, svc):
        svc.recommend(session_id="s7", top_k=5)
        svc.invalidate_cache("s7")
        assert svc.cache.get("s7:5") is None

    def test_scores_are_floats(self, svc):
        recs = svc.recommend(session_id="s8", top_k=3)
        for r in recs:
            assert isinstance(r["score"], float)


# ---------------------------------------------------------------------------
# Flask API endpoint tests
# ---------------------------------------------------------------------------

@pytest.fixture
def client(monkeypatch, svc):
    """Flask test client with the mocked service injected."""
    import app as flask_app
    monkeypatch.setattr(flask_app, "svc", svc)
    flask_app.app.config["TESTING"] = True
    with flask_app.app.test_client() as c:
        yield c


class TestFlaskAPI:

    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["status"] == "ok"
        assert "model" in data
        assert "timestamp" in data

    def test_recommendations_requires_session_id(self, client):
        resp = client.get("/api/v1/recommendations")
        assert resp.status_code == 400
        assert "session_id" in resp.get_json()["error"]

    def test_recommendations_returns_results(self, client):
        resp = client.get("/api/v1/recommendations?session_id=test-s1&top_k=3")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["count"] == 3
        assert len(data["recommendations"]) == 3

    def test_recommendations_with_viewed(self, client):
        resp = client.get(
            "/api/v1/recommendations?session_id=test-s2&viewed=2022,2026&top_k=5"
        )
        assert resp.status_code == 200
        ids = [r["id"] for r in resp.get_json()["recommendations"]]
        assert "2022" not in ids
        assert "2026" not in ids

    def test_recommendations_top_k_capped_at_10(self, client):
        resp = client.get("/api/v1/recommendations?session_id=test-s3&top_k=99")
        assert resp.status_code == 200
        assert resp.get_json()["count"] <= 10

    def test_popular_endpoint(self, client):
        resp = client.get("/api/v1/recommendations/popular?top_k=3")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["count"] == 3

    def test_feedback_valid(self, client):
        resp = client.post(
            "/api/v1/recommendations/feedback",
            json={"session_id": "s1", "product_id": "2022", "signal": "positive"}
        )
        assert resp.status_code == 201
        assert resp.get_json()["success"] is True

    def test_feedback_invalid_signal(self, client):
        resp = client.post(
            "/api/v1/recommendations/feedback",
            json={"session_id": "s1", "product_id": "2022", "signal": "meh"}
        )
        assert resp.status_code == 400

    def test_feedback_missing_fields(self, client):
        resp = client.post(
            "/api/v1/recommendations/feedback",
            json={"session_id": "s1"}
        )
        assert resp.status_code == 400

    def test_404_handler(self, client):
        resp = client.get("/api/v1/doesnotexist")
        assert resp.status_code == 404

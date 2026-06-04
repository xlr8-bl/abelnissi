"""
AgriMarket Recommendation Feature
Phase 3: Recommender Service
Author: AJEICHEK ABEL NISSI (CT23A010)

Loads the Phase 2 model artifacts and exposes a clean Python API
for the Flask routes to call. Handles:
  - TFLite model OR numpy fallback (auto-detected)
  - Known users (history in interaction matrix)
  - Cold-start users (session viewed products only)
  - In-memory LRU cache to avoid re-scoring on every request
  - Product metadata enrichment
"""

import json
import os
import time
from collections import OrderedDict
from functools import lru_cache

import numpy as np


# ---------------------------------------------------------------------------
# Simple TTL-aware LRU cache
# ---------------------------------------------------------------------------

class TTLCache:
    """
    Lightweight in-memory cache with time-to-live expiry.
    Avoids re-computing recommendations for the same session
    within a short window.
    """
    def __init__(self, maxsize: int = 512, ttl_seconds: int = 300):
        self._store: OrderedDict = OrderedDict()
        self._maxsize = maxsize
        self._ttl = ttl_seconds

    def get(self, key):
        if key not in self._store:
            return None
        value, ts = self._store[key]
        if time.time() - ts > self._ttl:
            del self._store[key]
            return None
        self._store.move_to_end(key)
        return value

    def set(self, key, value):
        if key in self._store:
            self._store.move_to_end(key)
        self._store[key] = (value, time.time())
        if len(self._store) > self._maxsize:
            self._store.popitem(last=False)

    def invalidate(self, key):
        self._store.pop(key, None)


# ---------------------------------------------------------------------------
# Model loader — supports TFLite and numpy fallback
# ---------------------------------------------------------------------------

class ModelLoader:
    """
    Auto-detects and loads the Phase 2 model.
    Tries TFLite first, falls back to numpy arrays.
    """

    def __init__(self, models_dir: str = "models"):
        self.models_dir = models_dir
        self.mode = None
        self.user_factors = None
        self.item_factors = None
        self._tflite_interpreter = None
        self._load()

    def _load(self):
        tflite_path = os.path.join(self.models_dir, "recommender.tflite")
        numpy_path  = os.path.join(self.models_dir, "user_factors.npy")

        if os.path.exists(tflite_path):
            self._load_tflite(tflite_path)
        elif os.path.exists(numpy_path):
            self._load_numpy()
        else:
            raise FileNotFoundError(
                f"No model found in {self.models_dir}/. "
                "Expected recommender.tflite or user_factors.npy + item_factors.npy. "
                "Run Phase 2 first."
            )

    def _load_tflite(self, path: str):
        try:
            import tensorflow as tf
            self._tflite_interpreter = tf.lite.Interpreter(model_path=path)
            self._tflite_interpreter.allocate_tensors()
            self._input  = self._tflite_interpreter.get_input_details()
            self._output = self._tflite_interpreter.get_output_details()
            self.mode = "tflite"
            print(f"[ModelLoader] Loaded TFLite model from {path}")
        except ImportError:
            print("[ModelLoader] TensorFlow not available, falling back to numpy")
            self._load_numpy()

    def _load_numpy(self):
        uf_path = os.path.join(self.models_dir, "user_factors.npy")
        if_path = os.path.join(self.models_dir, "item_factors.npy")
        self.user_factors = np.load(uf_path)
        self.item_factors = np.load(if_path)
        self.mode = "numpy"
        n_users, n_factors = self.user_factors.shape
        n_products = self.item_factors.shape[1]
        print(f"[ModelLoader] Loaded numpy model: {n_users} users × {n_products} products, {n_factors} factors")

    def score_user(self, user_idx: int) -> np.ndarray:
        """Return a score vector of length n_products for one user."""
        if self.mode == "tflite":
            interp = self._tflite_interpreter
            interp.set_tensor(self._input[0]["index"], np.array(user_idx, dtype=np.int32))
            interp.invoke()
            return interp.get_tensor(self._output[0]["index"])[0]
        else:
            return self.user_factors[user_idx] @ self.item_factors

    def score_cold_start(self, viewed_indices: list) -> np.ndarray:
        """
        Score for a user with no stored history.
        Creates a temporary user vector from the products they've seen
        this session, projects it into the latent space.
        """
        n_products = self.item_factors.shape[1]
        temp_row   = np.zeros(n_products, dtype=np.float32)
        for idx in viewed_indices:
            if 0 <= idx < n_products:
                temp_row[idx] = 1.0

        # Project: u_temp ≈ temp_row @ V.T
        u_temp = temp_row @ self.item_factors.T
        return u_temp @ self.item_factors

    @property
    def n_users(self) -> int:
        if self.user_factors is not None:
            return self.user_factors.shape[0]
        return -1

    @property
    def n_products(self) -> int:
        if self.item_factors is not None:
            return self.item_factors.shape[1]
        return -1


# ---------------------------------------------------------------------------
# Product catalogue
# ---------------------------------------------------------------------------

class ProductCatalogue:
    """Loads products.json and idx_to_product.json for metadata enrichment."""

    def __init__(self, data_dir: str = "data"):
        with open(os.path.join(data_dir, "products.json"), encoding="utf-8") as f:
            products_list = json.load(f)

        # Index by product id (string)
        self._by_id  = {str(p["id"]): p for p in products_list}
        # Index by model idx (int)
        self._by_idx = {int(p["idx"]): p for p in products_list}

        with open(os.path.join(data_dir, "idx_to_product.json"), encoding="utf-8") as f:
            raw = json.load(f)
        # {str(model_idx): product_id_string}
        self.idx_to_product_id = {int(k): str(v) for k, v in raw.items()}

    def get_by_idx(self, model_idx: int) -> dict:
        product_id = self.idx_to_product_id.get(model_idx)
        if product_id is None:
            return None
        return self._by_id.get(str(product_id))

    def get_by_product_id(self, product_id: str) -> dict:
        return self._by_id.get(str(product_id))

    def product_id_to_idx(self, product_id: str) -> int:
        prod = self._by_id.get(str(product_id))
        return prod["idx"] if prod else None


# ---------------------------------------------------------------------------
# Main service class
# ---------------------------------------------------------------------------

class RecommenderService:
    """
    Top-level service used by the Flask API.
    Combines ModelLoader + ProductCatalogue + TTLCache.
    """

    def __init__(self, models_dir: str = "models", data_dir: str = "data"):
        self.model     = ModelLoader(models_dir)
        self.catalogue = ProductCatalogue(data_dir)
        self.cache     = TTLCache(maxsize=512, ttl_seconds=300)

    def recommend(
        self,
        session_id: str,
        user_idx: int = None,
        viewed_product_ids: list = None,
        top_k: int = 5,
        exclude_product_ids: list = None
    ) -> list:
        """
        Core recommendation method.

        Args:
            session_id:          Cache key / identifier
            user_idx:            Row index in trained matrix (known users)
            viewed_product_ids:  Agromarket product IDs seen this session
            top_k:               Number of results to return
            exclude_product_ids: Products to suppress from results

        Returns:
            List of dicts: [{id, title, title_en, category, url, image_url, score}]
        """
        cache_key = f"{session_id}:{top_k}"
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        # Convert viewed product IDs → model indices
        viewed_indices   = []
        excluded_indices = []

        if viewed_product_ids:
            for pid in viewed_product_ids:
                idx = self.catalogue.product_id_to_idx(str(pid))
                if idx is not None:
                    viewed_indices.append(idx)

        if exclude_product_ids:
            for pid in exclude_product_ids:
                idx = self.catalogue.product_id_to_idx(str(pid))
                if idx is not None:
                    excluded_indices.append(idx)

        # Score
        if user_idx is not None and 0 <= user_idx < self.model.n_users:
            scores = self.model.score_user(user_idx)
        elif viewed_indices:
            scores = self.model.score_cold_start(viewed_indices)
        else:
            # No context at all — return most popular (highest average scores)
            scores = np.mean(
                self.model.user_factors @ self.model.item_factors, axis=0
            ) if self.model.user_factors is not None else np.zeros(self.model.n_products)

        # Mask excluded products
        mask = np.zeros(len(scores), dtype=bool)
        for idx in viewed_indices + excluded_indices:
            if 0 <= idx < len(scores):
                mask[idx] = True
        scores_copy = scores.copy()
        scores_copy[mask] = -np.inf

        # Pick top-k
        top_indices = np.argsort(scores_copy)[::-1][:top_k]

        # Enrich with metadata
        results = []
        for model_idx in top_indices:
            product = self.catalogue.get_by_idx(int(model_idx))
            if product is None:
                continue
            raw_score = float(scores[model_idx])
            results.append({
                "id":           product["id"],
                "title":        product["title"],
                "title_en":     product.get("title_en", product["title"]),
                "category":     product["category"],
                "category_label": product.get("category_label", product["category"]),
                "url":          product["url"],
                "image_url":    product.get("image_url", ""),
                "score":        round(raw_score, 4),
            })

        self.cache.set(cache_key, results)
        return results

    def invalidate_cache(self, session_id: str):
        """Call after a new event is tracked so next request is fresh."""
        for k in list(self.cache._store.keys()):
            if k.startswith(session_id + ":"):
                self.cache.invalidate(k)

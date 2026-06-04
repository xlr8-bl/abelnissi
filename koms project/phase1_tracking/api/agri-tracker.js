/**
 * AgriMarket Recommendation Feature
 * Phase 1: Client-Side Event Tracker
 * Author: AJEICHEK ABEL NISSI (CT23A010)
 *
 * HOW TO USE:
 *   Drop this <script> tag into the Agromarket site's HTML footer,
 *   just before </body>:
 *
 *   <script src="https://your-server.com/static/agri-tracker.js"></script>
 *
 * This script:
 *   - Generates/reads a session cookie
 *   - Detects the current page type (homepage, category, product listing)
 *   - Automatically fires the correct event to our tracking API
 *   - Listens for product clicks and logs them
 *   - Buffers events and sends them in batches to reduce network calls
 */

(function () {
  "use strict";

  // -------------------------------------------------------------------------
  // Config — update TRACKING_API_URL to your server's address
  // -------------------------------------------------------------------------

  var CONFIG = {
    TRACKING_API_URL: "https://your-recommender-server.com/api/v1/events/batch",
    SESSION_COOKIE: "agri_session",
    SESSION_EXPIRY_DAYS: 30,
    BATCH_DELAY_MS: 2000,         // Wait 2s before flushing buffered events
    PRODUCT_LINK_SELECTOR: "a[href*='/en/']",  // Matches Agromarket product links
    DEBUG: false
  };

  // -------------------------------------------------------------------------
  // Session management
  // -------------------------------------------------------------------------

  function getCookie(name) {
    var v = document.cookie.match("(^|;)\\s*" + name + "\\s*=\\s*([^;]+)");
    return v ? v.pop() : null;
  }

  function setCookie(name, value, days) {
    var d = new Date();
    d.setTime(d.getTime() + days * 24 * 60 * 60 * 1000);
    document.cookie = name + "=" + value + ";expires=" + d.toUTCString() + ";path=/;SameSite=Lax";
  }

  function getOrCreateSession() {
    var id = getCookie(CONFIG.SESSION_COOKIE);
    if (!id) {
      id = "s_" + Math.random().toString(36).substr(2, 9) + "_" + Date.now();
      setCookie(CONFIG.SESSION_COOKIE, id, CONFIG.SESSION_EXPIRY_DAYS);
    }
    return id;
  }

  // -------------------------------------------------------------------------
  // Page detection — reads Agromarket's URL structure
  // -------------------------------------------------------------------------

  function detectPageContext() {
    var path = window.location.pathname;
    var href = window.location.href;

    // Product/ad page: /en/{category}/{slug}-{id}.html  (e.g. -2022.html)
    var productMatch = path.match(/\/en\/[^/]+\/[^/]+-(\d+)\.html/);
    if (productMatch) {
      return {
        type: "product_view",
        product_id: productMatch[1],
        category: path.split("/")[2] || null
      };
    }

    // Category listing: /en/{category}  (no trailing number)
    var categoryMatch = path.match(/\/en\/([a-z0-9_]+)\/?$/);
    if (categoryMatch && categoryMatch[1] !== "index.html" && categoryMatch[1] !== "en") {
      return {
        type: "category_view",
        category: categoryMatch[1]
      };
    }

    // Homepage
    if (path === "/en/" || path === "/en/index.html" || path === "/en") {
      return { type: "homepage_view" };
    }

    return { type: "page_view" };
  }

  // -------------------------------------------------------------------------
  // Event buffer and flush
  // -------------------------------------------------------------------------

  var SESSION_ID = getOrCreateSession();
  var eventBuffer = [];
  var flushTimer = null;

  function scheduleFlush() {
    if (flushTimer) return;
    flushTimer = setTimeout(flush, CONFIG.BATCH_DELAY_MS);
  }

  function flush() {
    flushTimer = null;
    if (eventBuffer.length === 0) return;
    var payload = { events: eventBuffer.slice() };
    eventBuffer = [];

    if (CONFIG.DEBUG) {
      console.log("[AgriTracker] Flushing events:", payload);
    }

    // Use sendBeacon if available (survives page unload), else fetch
    var body = JSON.stringify(payload);
    if (navigator.sendBeacon) {
      var blob = new Blob([body], { type: "application/json" });
      navigator.sendBeacon(CONFIG.TRACKING_API_URL, blob);
    } else {
      fetch(CONFIG.TRACKING_API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: body,
        keepalive: true
      }).catch(function () {});  // Silently ignore network errors
    }
  }

  function track(eventData) {
    var event = Object.assign({
      session_id: SESSION_ID,
      page_url: window.location.href,
      referrer: document.referrer || null,
      ts: new Date().toISOString()
    }, eventData);

    // Attach user_id if Agromarket exposes it (check for a global variable or meta tag)
    var userMeta = document.querySelector('meta[name="user-id"]');
    if (userMeta) event.user_id = userMeta.content;

    eventBuffer.push(event);
    scheduleFlush();
  }

  // -------------------------------------------------------------------------
  // Auto-track current page on load
  // -------------------------------------------------------------------------

  var ctx = detectPageContext();
  if (ctx.type !== "page_view") {
    track(ctx);
  }

  // -------------------------------------------------------------------------
  // Track product link clicks (delegated listener — works with dynamic content)
  // -------------------------------------------------------------------------

  document.addEventListener("click", function (e) {
    var link = e.target.closest(CONFIG.PRODUCT_LINK_SELECTOR);
    if (!link) return;

    var href = link.getAttribute("href") || "";
    var productMatch = href.match(/\/en\/[^/]+\/[^/]+-(\d+)\.html/);
    if (!productMatch) return;

    var img = link.querySelector("img");
    track({
      type: "ad_click",
      product_id: productMatch[1],
      page_url: href,
      label: img ? img.alt : (link.textContent || "").trim().slice(0, 80)
    });

    // Don't flush immediately — the next page load will also fire a product_view
  });

  // -------------------------------------------------------------------------
  // Flush on page unload (catch users who leave immediately)
  // -------------------------------------------------------------------------

  window.addEventListener("pagehide", flush);
  window.addEventListener("beforeunload", flush);

  if (CONFIG.DEBUG) {
    console.log("[AgriTracker] Initialized. Session:", SESSION_ID, "Page:", ctx);
  }

})();

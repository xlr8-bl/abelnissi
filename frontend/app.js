/**
 * AgriMarket frontend logic. Vanilla JS, no framework, no build step.
 * Talks to the Phase 3 recommendation API; reuses the same session/feedback
 * contract as the original widget so the backend needs no changes.
 */
(function () {
  "use strict";

  // --- Config -------------------------------------------------------------
  var META = document.querySelector('meta[name="api-base-url"]');
  var API_BASE = (
    new URLSearchParams(location.search).get("api") ||
    (META && META.content) ||
    "http://localhost:5002"
  ).replace(/\/+$/, "");

  var TOP_K = 8;
  var SESSION_KEY = "agri_session";
  var VIEWED_KEY = "agri_viewed";
  var mode = "foryou"; // or "popular"

  // Demo catalogue so the "Browsing" chips have something to toggle.
  var DEMO_VIEWED = [
    { id: "2022", label: "Mangoes" },
    { id: "2026", label: "Avocados" },
    { id: "2096", label: "Chickens" },
    { id: "2013", label: "Cassava" }
  ];

  // Category art: gradient tile + glyph, so cards look great even if the
  // external product photo is slow to load (or doesn't load at all).
  var LEAF = '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6"/>';
  var WHEAT = '<path d="M2 22 16 8"/><path d="M3.47 12.53 5 11l1.53 1.53a3.5 3.5 0 0 1 0 4.94L5 19l-1.53-1.53a3.5 3.5 0 0 1 0-4.94Z"/><path d="M7.47 8.53 9 7l1.53 1.53a3.5 3.5 0 0 1 0 4.94L9 15l-1.53-1.53a3.5 3.5 0 0 1 0-4.94Z"/><path d="M11.47 4.53 13 3l1.53 1.53a3.5 3.5 0 0 1 0 4.94L13 11l-1.53-1.53a3.5 3.5 0 0 1 0-4.94Z"/>';
  var DROP = '<path d="M12 22a7 7 0 0 0 7-7c0-2-1-3.9-3-5.5s-3.5-4-4-6.5c-.5 2.5-2 4.9-4 6.5C6 11.1 5 13 5 15a7 7 0 0 0 7 7Z"/>';
  var BUG = '<path d="m8 2 1.88 1.88M14.12 3.88 16 2M9 7.13v-1a3.003 3.003 0 1 1 6 0v1"/><path d="M12 20c-3.3 0-6-2.7-6-6v-3a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v3c0 3.3-2.7 6-6 6Z"/><path d="M12 20v-9M6.53 9C4.6 8.8 3 7.1 3 5M6 13H2M3 21c0-2.1 1.7-3.9 3.8-4M20.97 5c0 2.1-1.6 3.8-3.5 4M22 13h-4M17.2 17c2.1.1 3.8 1.9 3.8 4"/>';
  var SPROUT = '<path d="M7 20h10M10 20c5.5-2.5.8-6.4 3-10M9.5 9.4c1.1.8 1.8 2.2 2.3 3.7-2 .4-3.5.4-4.8-.3-1.2-.6-2.3-1.9-3-4.2 2.8-.5 4.4 0 5.5.8ZM14.1 6a7 7 0 0 0-1.1 4c1.9-.1 3.3-.6 4.3-1.4 1-1 1.6-2.3 1.7-4.6-2.7.1-4 1-4.9 2Z"/>';
  var TREE = '<path d="M12 22v-7l-2-2M17 8v.8A6 6 0 0 1 13.8 20H10A6.5 6.5 0 0 1 7 8a5 5 0 0 1 10 0Z"/><path d="m14 14-2 2"/>';
  var FISH = '<path d="M6.5 12c.94-3.46 4.94-6 8.5-6 3.56 0 6.06 2.54 7 6-.94 3.47-3.44 6-7 6s-7.56-2.53-8.5-6Z"/><path d="M18 12v.5M16 17.93a9.77 9.77 0 0 1 0-11.86M7 10.67C7 8 5.58 5.97 2.73 5.5c-1 1.5-1 5 .23 6.5-1.24 1.5-1.24 5-.23 6.5C5.58 18.03 7 16 7 13.33"/>';

  var CAT = {
    fruitsetlegumes: { g: "linear-gradient(140deg,#22C55E,#15803D)", icon: LEAF },
    agroalimentaire: { g: "linear-gradient(140deg,#F59E0B,#D97706)", icon: DROP },
    tubercules:      { g: "linear-gradient(140deg,#A16207,#713F12)", icon: WHEAT },
    traitement:      { g: "linear-gradient(140deg,#14B8A6,#0F766E)", icon: BUG },
    plantations:     { g: "linear-gradient(140deg,#84CC16,#4D7C0F)", icon: SPROUT },
    sylviculture:    { g: "linear-gradient(140deg,#16A34A,#14532D)", icon: TREE },
    elevage1:        { g: "linear-gradient(140deg,#0EA5E9,#0369A1)", icon: FISH }
  };
  function catArt(c) { return CAT[c] || { g: "linear-gradient(140deg,#34D399,#15803D)", icon: SPROUT }; }

  // --- DOM ----------------------------------------------------------------
  var $ = function (id) { return document.getElementById(id); };
  var grid = $("grid"), statusEl = $("status"), statusText = $("statusText");
  var reasonEl = $("reason"), emptyEl = $("empty"), emptyTitle = $("emptyTitle"), emptyText = $("emptyText");
  var viewedChips = $("viewedChips"), refreshBtn = $("refreshBtn"), retryBtn = $("retryBtn");
  var tabForYou = $("tabForYou"), tabPopular = $("tabPopular");
  var segEl = document.querySelector(".seg"), toastEl = $("toast"), themeBtn = $("themeBtn");

  // --- Session + viewed ---------------------------------------------------
  function getSession() {
    var id = localStorage.getItem(SESSION_KEY);
    if (!id) { id = "s_" + Math.random().toString(36).slice(2, 11) + "_" + Date.now(); localStorage.setItem(SESSION_KEY, id); }
    return id;
  }
  var SESSION_ID = getSession();
  function getViewed() { try { return JSON.parse(localStorage.getItem(VIEWED_KEY)) || []; } catch (e) { return []; } }
  function setViewed(a) { localStorage.setItem(VIEWED_KEY, JSON.stringify(a)); }

  // --- Helpers ------------------------------------------------------------
  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function svg(inner, cls) { return '<svg class="' + (cls || "") + '" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + inner + "</svg>"; }
  function setStatus(state, text) { statusEl.setAttribute("data-state", state); statusText.textContent = text; }

  // Normalize raw model scores into a readable 62–99% "match" so bars rank
  // the set instead of every item slamming into 99%.
  function buildPct(recs) {
    var s = recs.map(function (r) { return r.score; });
    var max = Math.max.apply(null, s), min = Math.min.apply(null, s);
    return function (score) {
      if (max === min) return 90;
      return Math.round(62 + ((score - min) / (max - min)) * 37);
    };
  }

  var toastTimer;
  function toast(msg) {
    toastEl.innerHTML = svg('<path d="M20 6 9 17l-5-5"/>', "") + "<span>" + esc(msg) + "</span>";
    toastEl.hidden = false;
    requestAnimationFrame(function () { toastEl.classList.add("show"); });
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.classList.remove("show"); setTimeout(function () { toastEl.hidden = true; }, 280); }, 2800);
  }

  // --- Chips --------------------------------------------------------------
  var CHECK = svg('<path d="M20 6 9 17l-5-5"/>'), PLUS = svg('<path d="M12 5v14M5 12h14"/>');
  function renderChips() {
    var viewed = getViewed();
    viewedChips.innerHTML = "";
    DEMO_VIEWED.forEach(function (item) {
      var active = viewed.indexOf(item.id) !== -1;
      var b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.setAttribute("aria-pressed", active ? "true" : "false");
      b.innerHTML = (active ? CHECK : PLUS) + esc(item.label);
      b.addEventListener("click", function () {
        var v = getViewed(), i = v.indexOf(item.id);
        if (i === -1) v.push(item.id); else v.splice(i, 1);
        setViewed(v); renderChips();
        if (mode === "foryou") load();
      });
      viewedChips.appendChild(b);
    });
  }

  // --- Skeletons ----------------------------------------------------------
  function showSkeletons() {
    emptyEl.hidden = true; grid.hidden = false;
    var one = '<article class="card skeleton"><div class="card__media sk sk-media"></div>' +
      '<div class="card__body"><div class="sk sk-line"></div><div class="sk sk-line s2"></div>' +
      '<div class="sk sk-bar"></div></div></article>';
    grid.innerHTML = one.repeat(TOP_K);
  }

  // --- Cards --------------------------------------------------------------
  var UP = '<path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/>';
  var DOWN = '<path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/>';
  var ARROW = '<path d="M5 12h14M13 6l6 6-6 6"/>';

  function renderCards(recs) {
    var pct = buildPct(recs);
    grid.innerHTML = "";
    recs.forEach(function (p, i) {
      var art = catArt(p.category);
      var title = esc(p.title_en || p.title || "Product");
      var cat = esc(p.category_label || p.category || "");
      var match = pct(p.score);

      var card = document.createElement("article");
      card.className = "card"; card.setAttribute("role", "listitem");
      card.style.animationDelay = (i * 45) + "ms";
      card.innerHTML =
        '<div class="card__media" style="background:' + art.g + '">' +
          '<span class="rank">#' + (i + 1) + "</span>" +
          (cat ? '<span class="cat-tag">' + cat + "</span>" : "") +
          svg(art.icon, "card__glyph") +
        "</div>" +
        '<div class="card__body">' +
          '<h2 class="card__title">' + title + "</h2>" +
          '<div class="match">' +
            '<div class="match__row"><span class="match__label">Match</span><span class="match__val">' + match + '%</span></div>' +
            '<div class="track"><div class="track__fill"></div></div>' +
          "</div>" +
        "</div>" +
        '<div class="card__foot">' +
          '<a class="card__open" href="' + esc(p.url || "#") + '" target="_blank" rel="noopener">View ' + svg(ARROW) + "</a>" +
          '<button class="fbtn fbtn--up" type="button" aria-label="Helpful">' + svg(UP) + "</button>" +
          '<button class="fbtn fbtn--down" type="button" aria-label="Not relevant">' + svg(DOWN) + "</button>" +
        "</div>";

      // Load the real photo over the art tile. referrerPolicy="no-referrer"
      // bypasses the image host's hotlink protection (which blocks requests
      // carrying a cross-site Referer — e.g. from Firefox). On failure the
      // gradient art tile stays in place.
      if (p.image_url) {
        var img = new Image();
        img.referrerPolicy = "no-referrer";
        img.decoding = "async";
        img.loading = "lazy";
        img.alt = title;
        img.onerror = function () { img.remove(); };
        img.src = p.image_url;
        card.querySelector(".card__media").appendChild(img);
      }

      var fill = card.querySelector(".track__fill");
      requestAnimationFrame(function () { fill.style.width = match + "%"; });

      var up = card.querySelector(".fbtn--up"), down = card.querySelector(".fbtn--down");
      up.addEventListener("click", function () { up.classList.add("is-active"); down.classList.remove("is-active"); feedback(p.id, "positive"); toast("More like this"); });
      down.addEventListener("click", function () { down.classList.add("is-active"); up.classList.remove("is-active"); feedback(p.id, "negative"); card.style.opacity = ".45"; toast("Hidden — got it"); });

      grid.appendChild(card);
    });
  }

  function showEmpty(title, text) {
    grid.innerHTML = ""; grid.hidden = true; reasonEl.hidden = true;
    emptyTitle.textContent = title; emptyText.textContent = text; emptyEl.hidden = false;
  }

  // --- API ----------------------------------------------------------------
  function feedback(id, signal) {
    fetch(API_BASE + "/api/v1/recommendations/feedback", {
      method: "POST", headers: { "Content-Type": "application/json" }, keepalive: true,
      body: JSON.stringify({ session_id: SESSION_ID, product_id: id, signal: signal })
    }).catch(function () {});
  }

  function spin(on) { refreshBtn.classList.toggle("is-spinning", on); refreshBtn.disabled = on; }

  function load() {
    spin(true); showSkeletons(); setStatus("loading", "Loading…");
    var url, viewed = getViewed();
    if (mode === "popular") {
      url = API_BASE + "/api/v1/recommendations/popular?top_k=" + TOP_K;
    } else {
      var q = new URLSearchParams({ session_id: SESSION_ID, top_k: TOP_K });
      if (viewed.length) q.set("viewed", viewed.join(","));
      url = API_BASE + "/api/v1/recommendations?" + q.toString();
    }

    fetch(url, { headers: { Accept: "application/json" } })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (data) {
        var recs = (data && data.recommendations) || [];
        setStatus("ok", "Connected");
        if (!recs.length) { showEmpty("No matches yet", "Toggle a product above or load popular items."); return; }
        emptyEl.hidden = true; grid.hidden = false; reasonEl.hidden = false;
        reasonEl.textContent = mode === "popular"
          ? "Most popular products across all shoppers."
          : (viewed.length ? "Ranked from the products you’re browsing this session." : "A personalised starter set — toggle products above to tailor it.");
        renderCards(recs);
      })
      .catch(function (err) {
        setStatus("error", "API offline");
        showEmpty("Can’t reach the API", "Backend at " + API_BASE + " didn’t respond. Start it locally or set the API URL.");
        console.warn("[AgriMarket]", err);
      })
      .finally(function () { spin(false); });
  }

  // --- Mode toggle --------------------------------------------------------
  function setMode(m) {
    mode = m;
    var fy = m === "foryou";
    segEl.setAttribute("data-active", fy ? "foryou" : "popular");
    tabForYou.classList.toggle("is-active", fy); tabForYou.setAttribute("aria-selected", fy);
    tabPopular.classList.toggle("is-active", !fy); tabPopular.setAttribute("aria-selected", !fy);
    load();
  }

  // --- Wire up ------------------------------------------------------------
  tabForYou.addEventListener("click", function () { if (mode !== "foryou") setMode("foryou"); });
  tabPopular.addEventListener("click", function () { if (mode !== "popular") setMode("popular"); });
  refreshBtn.addEventListener("click", load);
  retryBtn.addEventListener("click", load);

  // Theme toggle: explicit choice wins over the browser/OS preference.
  themeBtn.addEventListener("click", function () {
    var current = document.documentElement.getAttribute("data-theme");
    if (!current) {
      // No explicit choice yet → flip away from whatever the system shows.
      var systemDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      current = systemDark ? "dark" : "light";
    }
    var next = current === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("agri_theme", next);
  });

  // --- Boot ---------------------------------------------------------------
  renderChips();
  load();
})();

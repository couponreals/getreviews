(function () {
  "use strict";
  var KEY = "gr-saved";
  function load() { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } }
  function store(list) { try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {} }
  function escapeHtml(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  // Mobile menu
  var toggle = document.querySelector(".menu-toggle"), nav = document.getElementById("main-nav");
  if (toggle && nav) toggle.addEventListener("click", function () {
    var open = nav.classList.toggle("open");
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
  });

  // Saved for later
  var panel = document.querySelector(".saved-panel"), scrim = document.querySelector(".scrim");
  var listEl = document.querySelector(".saved-list"), emptyEl = document.querySelector(".saved-empty");
  var countEl = document.querySelector(".saved-count");

  function render() {
    var saved = load();
    document.querySelectorAll("[data-save]").forEach(function (b) {
      var slug = JSON.parse(b.getAttribute("data-save")).slug;
      var on = saved.some(function (s) { return s.slug === slug; });
      b.setAttribute("aria-pressed", on ? "true" : "false");
      var label = b.querySelector("span");
      if (label) label.textContent = on ? "Saved" : "Save";
    });
    if (countEl) { countEl.textContent = saved.length; countEl.hidden = !saved.length; }
    if (listEl) {
      listEl.innerHTML = saved.map(function (s) {
        return '<li><a href="/' + encodeURIComponent(s.slug) + '/">' + escapeHtml(s.title) + "<small>" + escapeHtml(s.cat) +
          '</small></a><button type="button" data-remove="' + escapeHtml(s.slug) + '" aria-label="Remove">✕</button></li>';
      }).join("");
      emptyEl.hidden = saved.length > 0;
    }
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest("[data-save]");
    if (b) {
      e.preventDefault();
      var item = JSON.parse(b.getAttribute("data-save")), saved = load();
      var i = saved.findIndex(function (s) { return s.slug === item.slug; });
      if (i >= 0) saved.splice(i, 1); else saved.unshift(item);
      store(saved); render(); return;
    }
    var r = e.target.closest("[data-remove]");
    if (r) { store(load().filter(function (s) { return s.slug !== r.getAttribute("data-remove"); })); render(); return; }
    if (e.target.closest("[data-open-saved]")) { panel.hidden = false; scrim.hidden = false; return; }
    if (e.target.closest("[data-close-saved]")) { panel.hidden = true; scrim.hidden = true; }
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && panel && !panel.hidden) { panel.hidden = true; scrim.hidden = true; } });
  render();

  // Newsletter placeholder (no provider configured yet)
  document.querySelectorAll("form[data-pending]").forEach(function (f) {
    f.addEventListener("submit", function (e) {
      e.preventDefault();
      f.classList.add("done");
      f.querySelector(".nl-note").textContent = "Thanks! The newsletter isn't live yet — check back soon.";
    });
  });

  // Search page
  var q = document.getElementById("q");
  if (q) {
    var results = document.querySelector(".search-results"), status = document.querySelector(".search-status"), data = [];
    function run() {
      var terms = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      var hits = data.map(function (d) {
        var hay = (d.title + " " + d.description + " " + d.cat).toLowerCase(), body = d.text.toLowerCase(), score = 0;
        for (var i = 0; i < terms.length; i++) {
          var t = terms[i];
          if (hay.indexOf(t) >= 0) score += 5; else if (body.indexOf(t) >= 0) score += 1; else return null;
        }
        return { d: d, score: score };
      }).filter(Boolean).sort(function (a, b) { return b.score - a.score; });
      status.textContent = terms.length ? hits.length + " result" + (hits.length === 1 ? "" : "s") + " for “" + q.value.trim() + "”" : "All " + data.length + " guides";
      results.innerHTML = hits.map(function (h) {
        var d = h.d;
        return '<a class="result" href="/' + encodeURIComponent(d.slug) + '/"><span class="result-icon">' + d.icon + '</span><div><span class="eyebrow">' +
          escapeHtml(d.cat) + "</span><h3>" + escapeHtml(d.title) + "</h3><p>" + escapeHtml(d.description) + "</p></div></a>";
      }).join("");
      var url = new URL(location.href);
      if (q.value.trim()) url.searchParams.set("q", q.value.trim()); else url.searchParams.delete("q");
      history.replaceState(null, "", url);
    }
    fetch("/search-index.json").then(function (r) { return r.json(); }).then(function (j) {
      data = j; q.value = new URLSearchParams(location.search).get("q") || ""; run();
    });
    q.addEventListener("input", run);
  }
})();

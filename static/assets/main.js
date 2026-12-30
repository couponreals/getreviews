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

  // Topics dropdown
  document.querySelectorAll(".nav-drop").forEach(function (drop) {
    var btn = drop.querySelector(".nav-drop-btn");
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      var open = drop.classList.toggle("open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (e) {
      if (!drop.contains(e.target)) { drop.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); }
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && drop.classList.contains("open")) { drop.classList.remove("open"); btn.setAttribute("aria-expanded", "false"); btn.focus(); }
    });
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

  // Deals pages: the listed products are plain HTML; searching or sorting loads the full list
  document.querySelectorAll(".deal-browser").forEach(function (box) {
    var PAGE = 48, shown = PAGE, all = null, loading = false, timer;
    var input = box.querySelector(".deal-q"), sort = box.querySelector(".deal-sort");
    var results = box.querySelector(".deal-results"), first = box.querySelector(".deal-first");
    var status = box.querySelector(".deal-status"), more = box.querySelector(".deal-more button");
    // Fields: 0 name, 1 store, 2 discount, 3 price, 4 price text, 5 old price text, 6 link, 7 image, 8 end date
    function card(d) {
      return '<article class="deal"><a href="' + escapeHtml(d[6]) + '" rel="sponsored nofollow noopener" target="_blank"><div class="deal-img"><img src="' +
        escapeHtml(d[7]) + '" alt="" loading="lazy" referrerpolicy="no-referrer"><span class="deal-off">' + d[2] + '% off</span></div><div class="deal-body"><span class="eyebrow">' +
        escapeHtml(d[1]) + "</span><h3>" + escapeHtml(d[0]) + '</h3><p class="deal-price"><b>' + escapeHtml(d[4]) + '</b> <s><span class="sr-only">Was </span>' + escapeHtml(d[5]) + "</s></p>" +
        (d[8] ? '<span class="deal-ends">Ends ' + escapeHtml(d[8]) + "</span>" : "") + '<span class="deal-go">See it at the store</span></div></a></article>';
    }
    function draw() {
      var terms = input.value.toLowerCase().trim().split(/\s+/).filter(Boolean), by = sort ? sort.value : "off";
      var active = terms.length > 0 || by !== "off";
      results.hidden = !active; first.hidden = active;
      if (!active) { status.textContent = ""; return; }
      if (!all) {
        status.textContent = "Loading deals…";
        if (loading) return;
        loading = true;
        fetch(box.getAttribute("data-src")).then(function (r) { if (!r.ok) throw r; return r.json(); })
          .then(function (j) { all = j; loading = false; draw(); })
          .catch(function () { loading = false; results.hidden = true; first.hidden = false; status.textContent = "The search couldn't load. Check your connection and try again."; });
        return;
      }
      var hits = all.filter(function (d) {
        var text = (d[0] + " " + d[1]).toLowerCase();
        return terms.every(function (t) { return text.indexOf(t) >= 0; });
      });
      if (by !== "off") hits.sort(function (a, b) { return by === "low" ? a[3] - b[3] : b[3] - a[3]; });
      results.firstElementChild.innerHTML = hits.slice(0, shown).map(card).join("");
      status.textContent = hits.length ? hits.length.toLocaleString("en-US") + " deal" + (hits.length === 1 ? "" : "s") : "No deals match. Try another word.";
      more.hidden = hits.length <= shown;
    }
    input.addEventListener("input", function () { shown = PAGE; clearTimeout(timer); timer = setTimeout(draw, 150); });
    if (sort) sort.addEventListener("change", function () { shown = PAGE; draw(); });
    more.addEventListener("click", function () { shown += PAGE; draw(); });
    draw();
  });

  // Store Reviews: the category links show one group; without JavaScript they jump to it
  var cats = document.querySelector(".store-cats");
  if (cats) {
    var chips = Array.prototype.slice.call(cats.querySelectorAll("a"));
    var pick = function () {
      var slug = location.hash.slice(1);
      if (!chips.some(function (a) { return a.dataset.cat === slug; })) slug = "";
      chips.forEach(function (a) { if (a.dataset.cat === slug) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
      document.querySelectorAll(".store-group, .store-table tbody tr").forEach(function (el) { el.hidden = !!slug && el.dataset.cat !== slug; });
    };
    cats.addEventListener("click", function (e) {
      var a = e.target.closest("a");
      if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      history.replaceState(null, "", a.dataset.cat ? "#" + a.dataset.cat : location.pathname);
      pick();
    });
    window.addEventListener("hashchange", pick);
    pick();
  }

  // Banner slots: a random store in each, never the same store twice on a page
  var promoData = document.getElementById("promo-data");
  if (promoData) {
    var stores = JSON.parse(promoData.textContent), wide = window.matchMedia("(min-width:1240px)").matches;
    for (var n = stores.length - 1; n > 0; n--) {
      var k = Math.floor(Math.random() * (n + 1)), swap = stores[n];
      stores[n] = stores[k]; stores[k] = swap;
    }
    // Side banners go first, because fewer stores have that size
    Array.prototype.slice.call(document.querySelectorAll("[data-promo]")).map(function (el) {
      var sizes = el.dataset.promo.split("|");
      return { el: el, size: wide ? sizes[0] : sizes[sizes.length - 1] };
    }).filter(function (s) { return getComputedStyle(s.el).display !== "none"; })
      .sort(function (a, b) { return (b.size === "side") - (a.size === "side"); })
      .forEach(function (s) {
        var i = stores.findIndex(function (b) { return b[s.size]; });
        if (i < 0) { s.el.hidden = true; return; }
        var b = stores.splice(i, 1)[0], a = document.createElement("a"), img = new Image();
        a.href = b[s.size][0]; a.target = "_blank"; a.rel = "sponsored nofollow noopener";
        img.alt = b.name + " ad";
        img.onerror = function () { s.el.hidden = true; };
        s.el.classList.add("promo-" + s.size);
        a.appendChild(img); s.el.appendChild(a);
        img.src = b[s.size][1];
      });
  }

  // Home page strip: drop banners that don't load
  document.querySelectorAll(".promo-strip img").forEach(function (img) {
    function drop() {
      img.parentNode.remove();
      if (!document.querySelector(".promo-strip img")) document.querySelector(".promo-strip").hidden = true;
    }
    if (img.complete && !img.naturalWidth) drop(); else img.addEventListener("error", drop);
  });

  // Copy a coupon code on store reviews
  document.querySelectorAll(".coupon-code").forEach(function (b) {
    b.addEventListener("click", function () {
      var label = b.querySelector("span");
      function done(text) {
        label.textContent = text;
        setTimeout(function () { label.textContent = "Copy"; }, 2000);
      }
      function select() {
        var r = document.createRange(), sel = getSelection();
        r.selectNodeContents(b.querySelector("b")); sel.removeAllRanges(); sel.addRange(r);
        done("Selected");
      }
      if (navigator.clipboard) navigator.clipboard.writeText(b.dataset.code).then(function () { done("Copied"); }, select);
      else select();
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
        return '<a class="result" href="' + escapeHtml(d.url || "/" + encodeURIComponent(d.slug) + "/") + '"><div><span class="eyebrow">' +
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

(function () {
  "use strict";
  var STALE_DAYS = 2;
  var TYPES = ["talk", "article", "manual", "other"];
  var LABEL = { talk: "Talks", article: "Articles", manual: "Lessons & manuals", other: "Other" };
  var SINGULAR = { talk: "Talk", article: "Article", manual: "Manual", other: "Other" };
  var $ = function (id) { return document.getElementById(id); };

  function getJSON(path) {
    return fetch(path, { cache: "no-cache" }).then(function (r) {
      if (!r.ok) { throw new Error(path + " -> HTTP " + r.status); }
      return r.json();
    });
  }
  function isoDay(s) { var p = s.split("-").map(Number); return Date.UTC(p[0], p[1] - 1, p[2]); }
  function fmt(s, opts) { opts.timeZone = "UTC"; return new Date(isoDay(s)).toLocaleDateString(undefined, opts); }
  function prettyDate(s) { return fmt(s, { weekday: "long", year: "numeric", month: "long", day: "numeric" }); }
  function shortDate(s) { return fmt(s, { month: "short", day: "numeric" }); }
  function todayIn(tz) {
    try { return new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date()); }
    catch (e) { return new Date().toISOString().slice(0, 10); }
  }
  function safeUrl(u) { return typeof u === "string" && /^https:\/\//i.test(u) ? u : null; }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) { n.className = cls; }
    if (text != null) { n.textContent = text; }
    return n;
  }
  function notice(msg) { var n = $("notice"); n.textContent = msg; n.hidden = !msg; }
  function typeOf(it) { return TYPES.indexOf(it.type) >= 0 ? it.type : "other"; }
  // Search results sometimes lack a speaker; the model says so in words. Don't show that.
  function byline(it) {
    var s = (it.speaker_or_author || "").trim();
    return !s || /not (identified|specified|available|listed)|unknown/i.test(s) ? "" : s;
  }

  var activeFilter = "all";

  function applyFilter() {
    var cards = $("items").children, shown = 0;
    for (var i = 0; i < cards.length; i++) {
      var match = activeFilter === "all" || cards[i].getAttribute("data-type") === activeFilter;
      cards[i].hidden = !match;
      if (match) { shown++; }
    }
    $("count").textContent = cards.length ? "Showing " + shown + " of " + cards.length : "";
    var chips = $("filters").children;
    for (var j = 0; j < chips.length; j++) {
      chips[j].setAttribute("aria-pressed", String(chips[j].getAttribute("data-filter") === activeFilter));
    }
  }

  function buildFilters(items) {
    var box = $("filters");
    box.textContent = "";
    var counts = {};
    items.forEach(function (it) { counts[typeOf(it)] = (counts[typeOf(it)] || 0) + 1; });
    var kinds = TYPES.filter(function (t) { return counts[t]; });
    box.hidden = kinds.length < 2;
    if (box.hidden) { return; }
    [["all", "All (" + items.length + ")"]].concat(kinds.map(function (t) {
      return [t, LABEL[t] + " (" + counts[t] + ")"];
    })).forEach(function (p) {
      var b = el("button", "chip", p[1]);
      b.type = "button";
      b.setAttribute("data-filter", p[0]);
      b.addEventListener("click", function () { activeFilter = p[0]; applyFilter(); });
      box.appendChild(b);
    });
  }

  function render(data, isToday) {
    $("date").textContent = prettyDate(data.date);
    $("chapter").textContent = data.chapter;
    var cu = safeUrl(data.chapter_url);
    $("chapter-link-wrap").hidden = !cu;
    if (cu) { $("chapter-link").href = cu; }
    document.title = data.chapter + " | Daily Book of Mormon Study Links";

    var msgs = [];
    if (data.dry_run) { msgs.push("This is sample data from a dry run, not real search results."); }
    if (isToday) {
      var age = Math.round((isoDay(todayIn(data.timezone || "UTC")) - isoDay(data.date)) / 864e5);
      if (age > STALE_DAYS) {
        msgs.push("These links are from " + prettyDate(data.date) + ". Today's update hasn't arrived yet; please check back later.");
      }
    }
    notice(msgs.join(" "));

    var items = data.items || [];
    activeFilter = "all";
    var ul = $("items");
    ul.textContent = "";
    items.forEach(function (it) {
      var t = typeOf(it);
      var li = el("li", "card " + t);
      li.setAttribute("data-type", t);
      var kind = el("p", "kind", SINGULAR[t]);
      if (it.year) { kind.appendChild(el("span", "year", String(it.year))); }
      li.appendChild(kind);
      li.appendChild(el("h3", null, it.title));
      var by = byline(it);
      if (by) { li.appendChild(el("p", "byline", by)); }
      li.appendChild(el("p", "why", it.why_relevant));
      var href = safeUrl(it.url);
      if (href) {
        var a = el("a", "link");
        a.appendChild(document.createTextNode("Read on churchofjesuschrist.org "));
        a.appendChild(el("span", null, "\u2197")).setAttribute("aria-hidden", "true");
        a.appendChild(el("span", "visually-hidden", "(opens in a new tab): " + it.title));
        a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer";
        li.appendChild(a);
      }
      ul.appendChild(li);
    });
    buildFilters(items);
    applyFilter();
  }

  function renderPrev(index, current) {
    var list = $("prev-list");
    list.textContent = "";
    var dates = (index && index.dates) || [];
    dates.forEach(function (d) {
      var li = el("li");
      var a = el("a", null, shortDate(d.date) + (d.chapter ? " \u00b7 " + d.chapter : ""));
      a.href = "#" + d.date;
      if (d.date === current) { a.setAttribute("aria-current", "true"); }
      li.appendChild(a);
      list.appendChild(li);
    });
    $("prev").hidden = dates.length === 0;
  }

  var index = null, todayData = null;

  function show() {
    var hash = location.hash.slice(1);
    if (/^\d{4}-\d{2}-\d{2}$/.test(hash) && (!todayData || hash !== todayData.date)) {
      getJSON("data/archive/" + hash + ".json").then(function (d) {
        render(d, false); renderPrev(index, hash);
      }).catch(function () { notice("Couldn't load " + hash + "."); });
    } else if (todayData) {
      render(todayData, true); renderPrev(index, todayData.date);
    }
  }

  window.addEventListener("hashchange", show);

  getJSON("data/index.json").catch(function () { return null; }).then(function (i) {
    index = i;
    return getJSON("data/today.json").catch(function () { return null; });
  }).then(function (t) {
    todayData = t;
    if (!t) {
      $("date").textContent = "";
      $("chapter").textContent = "No study links yet";
      notice("Today's links aren't available yet. The page is updated once a day; please check back soon.");
      renderPrev(index, "");
      if (location.hash.length > 1) { show(); }
      return;
    }
    show();
  });
})();

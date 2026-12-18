(function () {
  "use strict";
  var STALE_DAYS = 2;
  var $ = function (id) { return document.getElementById(id); };

  function getJSON(path) {
    return fetch(path, { cache: "no-cache" }).then(function (r) {
      if (!r.ok) { throw new Error(path + " -> HTTP " + r.status); }
      return r.json();
    });
  }
  function isoDay(s) { var p = s.split("-").map(Number); return Date.UTC(p[0], p[1] - 1, p[2]); }
  function prettyDate(s) {
    return new Date(isoDay(s)).toLocaleDateString(undefined,
      { weekday: "long", year: "numeric", month: "long", day: "numeric", timeZone: "UTC" });
  }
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

    var ul = $("items");
    ul.textContent = "";
    (data.items || []).forEach(function (it) {
      var li = el("li", "card");
      li.appendChild(el("h3", null, it.title));
      var meta = el("p", "meta");
      if (it.speaker_or_author) { meta.appendChild(el("span", null, it.speaker_or_author)); }
      if (it.year) { meta.appendChild(el("span", null, String(it.year))); }
      var t = ["talk", "article", "manual"].indexOf(it.type) >= 0 ? it.type : "other";
      meta.appendChild(el("span", "badge " + t, t));
      li.appendChild(meta);
      li.appendChild(el("p", null, it.why_relevant));
      var href = safeUrl(it.url);
      if (href) {
        var a = el("a", "btn", "Read on churchofjesuschrist.org");
        a.href = href; a.target = "_blank"; a.rel = "noopener noreferrer";
        a.setAttribute("aria-label", "Read \"" + it.title + "\" on churchofjesuschrist.org (opens in a new tab)");
        li.appendChild(a);
      }
      ul.appendChild(li);
    });
  }

  function renderPrev(index, current) {
    var list = $("prev-list");
    list.textContent = "";
    var dates = (index && index.dates) || [];
    dates.forEach(function (d) {
      var li = el("li");
      var a = el("a", null, d.date + (d.chapter ? " \u00b7 " + d.chapter : ""));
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

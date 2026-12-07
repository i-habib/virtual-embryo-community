/* VEC Wrapped: team search and recap copy. Reads only the embedded JSON. No network. */
(function () {
  "use strict";

  var SVGNS = "http://www.w3.org/2000/svg"; // a namespace constant, not a request
  var TRACK_NAMES = ["human", "agent"];
  var MAX_SHOWN = 60;
  var SCALE_MAX = 300;
  var NOT_LISTED = "Not listed on any capture in this window.";

  var data = JSON.parse(document.getElementById("wrapped-data").textContent);
  var teams = data.teams;
  var bySlug = Object.create(null);
  teams.forEach(function (t) { bySlug[t.slug] = t; });

  var search = document.getElementById("team-search");
  var results = document.getElementById("team-results");
  var summary = document.getElementById("team-summary");
  var panel = document.getElementById("team-panel");
  var current = null;

  function node(tag, props, kids) {
    var n = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      if (k === "text") { n.textContent = props[k]; }
      else if (k === "className") { n.className = props[k]; }
      else { n.setAttribute(k, props[k]); }
    });
    (kids || []).forEach(function (c) {
      n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return n;
  }

  function svgNode(tag, attrs) {
    var n = document.createElementNS(SVGNS, tag);
    Object.keys(attrs).forEach(function (k) { n.setAttribute(k, String(attrs[k])); });
    return n;
  }

  function fmt(x) { return x === null || x === undefined ? "n/a" : x.toFixed(2); }

  function matches(q) {
    var needle = q.trim().toLowerCase();
    if (!needle) { return teams; }
    return teams.filter(function (t) { return t.name.toLowerCase().indexOf(needle) !== -1; });
  }

  function renderResults() {
    var found = matches(search.value);
    results.textContent = "";
    found.slice(0, MAX_SHOWN).forEach(function (t) {
      var pressed = current === t.slug ? "true" : "false";
      var btn = node("button", { type: "button", className: "pick", "data-slug": t.slug, "aria-pressed": pressed },
        [t.name, node("span", { className: "where", text: "  (" + t.where.join("; ") + ")" })]);
      results.appendChild(node("li", {}, [btn]));
    });
    var msg = found.length + (found.length === 1 ? " team matches." : " teams match.");
    if (found.length > MAX_SHOWN) { msg += " Showing the first " + MAX_SHOWN + "; type more to narrow."; }
    summary.textContent = msg;
  }

  // Same text as build_wrapped.compose_recap (the Python reference); tests compare the two.
  function composeRecap(t) {
    var out = ["VEC Wrapped recap: " + t.name].concat(data.recapHeader);
    data.windows.forEach(function (w) {
      var entry = t.windows[w.id];
      out.push("");
      out.push(w.head);
      if (entry) {
        entry.lines.forEach(function (l) { out.push("- " + l); });
      } else {
        out.push("- " + NOT_LISTED);
      }
      if (w.caution) { out.push("- Caution: " + w.caution); }
    });
    return out.join("\n");
  }

  function renderWindow(t, w) {
    var sec = node("section", { className: "team-window", "aria-labelledby": "tw-" + w.id });
    sec.appendChild(node("h4", { id: "tw-" + w.id, text: w.title }));
    sec.appendChild(node("p", { text: w.head }));
    if (w.caution) { sec.appendChild(node("p", { className: "caution", text: "Caution: " + w.caution })); }
    var entry = t.windows[w.id];
    if (!entry) {
      sec.appendChild(node("p", { className: "muted", text: NOT_LISTED }));
      return sec;
    }
    sec.appendChild(node("ul", { className: "facts" }, entry.lines.map(function (l) {
      return node("li", { text: l });
    })));
    sec.appendChild(sparkline(w, entry.entries, t.name));
    sec.appendChild(valuesTable(w, entry.entries));
    return sec;
  }

  function sparkline(w, entries, name) {
    var W = 560, H = 170, padL = 40, padR = 10, padT = 10, padB = 28;
    var span = Math.max(1, w.end_idx - w.start_idx);
    function x(i) { return padL + ((i - w.start_idx) / span) * (W - padL - padR); }
    function y(v) { return padT + (1 - v / SCALE_MAX) * (H - padT - padB); }
    var svg = svgNode("svg", {
      viewBox: "0 0 " + W + " " + H, role: "img", "class": "spark", focusable: "false",
      "aria-label": name + ", total by capture day in " + w.title + ". Lines break where a day has no capture or the team is not listed. The table below gives every value."
    });
    [0, 100, 200, 300].forEach(function (v) {
      svg.appendChild(svgNode("line", { x1: padL, x2: W - padR, y1: y(v), y2: y(v), "class": "grid" }));
      var lab = svgNode("text", { x: padL - 6, y: y(v) + 4, "text-anchor": "end" });
      lab.textContent = String(v);
      svg.appendChild(lab);
    });
    svg.appendChild(svgNode("line", { x1: padL, x2: padL, y1: padT, y2: H - padB, "class": "axis" }));
    var first = svgNode("text", { x: padL, y: H - 8, "text-anchor": "start" });
    first.textContent = data.days[w.start_idx];
    var last = svgNode("text", { x: W - padR, y: H - 8, "text-anchor": "end" });
    last.textContent = data.days[w.end_idx];
    svg.appendChild(first);
    svg.appendChild(last);

    var run = [];
    function flush() {
      if (run.length > 1) {
        svg.appendChild(svgNode("polyline", {
          "class": "line",
          points: run.map(function (p) { return x(p[0]).toFixed(1) + "," + y(p[1]).toFixed(1); }).join(" ")
        }));
      }
      run.forEach(function (p) {
        svg.appendChild(svgNode("circle", { "class": "dot", cx: x(p[0]).toFixed(1), cy: y(p[1]).toFixed(1), r: 3 }));
      });
      run = [];
    }
    var prevIdx = null;
    entries.forEach(function (e) {
      if (prevIdx !== null && e[0] !== prevIdx + 1) { flush(); }
      run.push([e[0], e[3]]);
      prevIdx = e[0];
    });
    flush();
    return svg;
  }

  function valuesTable(w, entries) {
    var head = node("tr", {}, ["Date", "Track", "Rank", "Total", "T1", "T2", "T3"].map(function (c) {
      return node("th", { scope: "col", text: c });
    }));
    var body = node("tbody", {}, entries.map(function (e) {
      return node("tr", {}, [
        node("td", { text: data.days[e[0]] }),
        node("td", { text: TRACK_NAMES[e[1]] }),
        node("td", { text: "#" + e[2] }),
        node("td", { text: fmt(e[3]) }),
        node("td", { text: fmt(e[4]) }),
        node("td", { text: fmt(e[5]) }),
        node("td", { text: fmt(e[6]) })
      ]);
    }));
    var tbl = node("table", {}, [
      node("caption", { text: "Captured values, " + w.title + " (" + entries.length + " captures)" }),
      node("thead", {}, [head]), body
    ]);
    return node("details", {}, [node("summary", { text: "Dated values table" }), tbl]);
  }

  function fallbackCopy(text) {
    var ta = node("textarea", { readonly: "readonly", "aria-hidden": "true" });
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  function copyRecap(text, statusEl) {
    function done(ok) {
      statusEl.textContent = ok
        ? "Recap copied."
        : "Copy did not work in this browser. Select the recap text and copy it by hand.";
    }
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(fallbackCopy(text)); });
    } else {
      done(fallbackCopy(text));
    }
  }

  function renderRecap(t) {
    var recap = composeRecap(t);
    var status = node("p", { className: "copy-status", role: "status" });
    var btn = node("button", { type: "button", className: "primary", text: "Copy recap" });
    btn.addEventListener("click", function () { copyRecap(recap, status); });
    return node("section", { className: "recap-wrap", "aria-labelledby": "recap-h" }, [
      node("h4", { id: "recap-h", text: "Copyable recap" }),
      node("p", { className: "note", text: "Plain text with the archive caveats included." }),
      btn, status,
      node("pre", { className: "recap", tabindex: "0", text: recap })
    ]);
  }

  function renderTeam(t) {
    panel.textContent = "";
    panel.appendChild(node("h3", { id: "team-heading", tabindex: "-1", text: t.name }));
    panel.appendChild(node("p", { className: "note", text: "Archived, not official. Each window is shown on its own, and the windows are not compared." }));
    data.windows.forEach(function (w) { panel.appendChild(renderWindow(t, w)); });
    panel.appendChild(renderRecap(t));
  }

  function select(slug, moveFocus) {
    var t = bySlug[slug];
    if (!t) { current = null; panel.hidden = true; renderResults(); return; }
    current = slug;
    panel.hidden = false;
    renderTeam(t);
    renderResults();
    if (moveFocus) { document.getElementById("team-heading").focus(); }
  }

  function fromHash() {
    var m = /^#team=(.+)$/.exec(window.location.hash);
    if (m) { select(decodeURIComponent(m[1]), false); }
  }

  results.addEventListener("click", function (e) {
    var target = e.target;
    var btn = target && target.closest ? target.closest("button[data-slug]") : null;
    if (!btn) { return; }
    var slug = btn.getAttribute("data-slug");
    try { history.replaceState(null, "", "#team=" + encodeURIComponent(slug)); } catch (err) { /* keep going */ }
    select(slug, true);
  });
  search.addEventListener("input", renderResults);
  window.addEventListener("hashchange", fromHash);
  window.VECWrapped = { composeRecap: composeRecap };
  renderResults();
  fromHash();
})();

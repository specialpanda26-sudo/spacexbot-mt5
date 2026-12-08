/* MK3: "Markets I trade" card (Bot tab). Anyone signed in ticks the markets their MT5 bot trades. Uses GET/POST /api/markets. */
(function () {
  "use strict";
  if (!window.SXA) return;
  var vb = document.getElementById("view-bot"); if (!vb) return;
  function me() { try { return SXA.user(); } catch (e) { return null; } }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  var C = document.createElement("div"); C.className = "card"; C.id = "mktc"; C.hidden = true;
  var after = document.getElementById("botstatec"); vb.insertBefore(C, after ? after.nextSibling : vb.firstChild);
  var S = null, PICK = {}, ALL = true, DIRTY = false, BUSY = false, MSG = "", SIG = "", LH = "";
  var COIN = /^(BTC|ETH|LTC|XRP|SOL|BNB|DOGE|ADA|BCH)USD/;
  function take(j) { S = j; ALL = !!j.all; PICK = {}; (j.chosen || []).forEach(function (x) { PICK[x] = 1; }); DIRTY = false; }
  function rows() {
    var seen = {}, out = [], sent = {}; (S.markets || []).forEach(function (m) { sent[m.sym] = m; });
    (S.catalog || []).forEach(function (c) { seen[c.sym] = 1; out.push({ sym: c.sym, name: c.name }); });
    Object.keys(sent).concat(Object.keys(PICK)).forEach(function (s) { if (!seen[s]) { seen[s] = 1; out.push({ sym: s, name: "" }); } });
    return out.map(function (r) { r.m = sent[r.sym]; return r; });
  }
  function html() {
    var h = '<div class="card-head"><h2>Markets I trade</h2>' + (S ? '<span class="chip info">' + (ALL ? "All" : Object.keys(PICK).length + " picked") + "</span>" : "") + "</div>";
    if (!S) return h + '<p class="note">' + esc(MSG || "Loading...") + "</p>";
    h += '<p class="note">Tick the markets your bot may trade. A market you leave unticked (gold, for example) gets no new orders. Trades already open are never touched. The same names must be in the Symbols input of your EA.</p>';
    h += '<label class="note" style="display:flex;gap:8px;align-items:center;font-weight:800"><input type="checkbox" data-all="1"' + (ALL ? " checked" : "") + '> Every market my EA sends</label>';
    if (!ALL) {
      h += '<div style="display:flex;flex-direction:column;gap:6px;margin:8px 0">' + rows().map(function (r) {
        var bad = S.ea_known && r.m && !r.m.sent_by_ea || (S.ea_known && !r.m);
        return '<label class="note" style="display:flex;gap:8px;align-items:center"><input type="checkbox" data-m="' + esc(r.sym) + '"' + (PICK[r.sym] ? " checked" : "") + "> <b>" + esc(r.sym) + "</b> " + esc(r.name) + (bad ? ' <span class="chip watch">EA not sending</span>' : "") + "</label>";
      }).join("") + "</div>";
      var keys = Object.keys(PICK);
      if (S.weekend_now && keys.length && !keys.some(function (k) { return COIN.test(k); })) h += '<p class="note">It is the weekend: gold and forex rest. Tick Bitcoin or Ethereum to trade now.</p>';
    }
    if (MSG) h += '<p class="note" style="color:var(--bad)">' + esc(MSG) + "</p>";
    return h + '<div class="jrow"><button type="button" class="btn primary" data-save="1"' + (BUSY || !DIRTY ? " disabled" : "") + ">Save my markets</button></div>";
  }
  function paint() {
    var u = me(), on = !!(u && u.verified); C.hidden = !on; C.style.display = on ? "" : "none";
    if (!on) { if (LH) { C.innerHTML = ""; LH = ""; } return; }
    var h = html(); if (h !== LH) C.innerHTML = LH = h;
  }
  function load() {
    var u = me(); if (!u || !u.verified || BUSY || DIRTY) return; BUSY = true;
    SXA.api("/api/markets").then(function (j) { take(j); MSG = ""; }, function () { if (!S) MSG = "Cannot reach the server."; }).then(function () { BUSY = false; paint(); });
  }
  C.addEventListener("click", function (e) {
    var t = e.target; if (!S || BUSY || !t || !t.closest) return;
    var a = t.closest("[data-all]"), m = t.closest("[data-m]"), sv = t.closest("[data-save]");
    if (a) { ALL = !!a.checked; DIRTY = true; MSG = ""; paint(); }
    else if (m) { var k = m.getAttribute("data-m"); if (m.checked) PICK[k] = 1; else delete PICK[k]; DIRTY = true; MSG = ""; paint(); }
    else if (sv && DIRTY) {
      BUSY = true; MSG = ""; paint();
      SXA.api("/api/markets", { method: "POST", body: ALL ? { mode: "all" } : { markets: Object.keys(PICK) } }).then(function (j) { take(j); BUSY = false; if (window.sxToast) window.sxToast("Markets saved"); paint(); },
        function (x) { MSG = (x && x.message) || "Not saved."; BUSY = false; paint(); });
    }
  });
  setInterval(function () {
    var u = me(), sg = u ? [u.uid, !!u.verified].join("|") : "";
    if (sg !== SIG) { SIG = sg; S = null; DIRTY = false; MSG = ""; paint(); if (u) load(); return; }
    if (u && u.verified && vb.classList.contains("on") && !document.hidden) load();
  }, 15000);
  new MutationObserver(function () { if (vb.classList.contains("on")) load(); }).observe(vb, { attributes: true, attributeFilter: ["class"] });
  paint();
})();

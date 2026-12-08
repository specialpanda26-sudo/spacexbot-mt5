/* PM4: Admin panel card "WhatsApp groups". Shows whether the bridge (the bot's WhatsApp number) is online, the master switch, which kinds of signal go out
   (Everything / Burst only / Bot signals only), every group the bot number is in with a tick box and a Test button, and the log of what was sent (BUY or SELL, market, burst or bot, group, status).
   It reads GET /api/admin/wa, saves with POST /api/admin/wa (only what was changed) and tests with POST /api/admin/wa/test. The server checks every value and only an admin can call these.
   Nothing is stored on the device. The panel is one string in index.html, so this file waits for the empty <div id="aWa"> and fills it each time the panel opens. */
(function (root, factory) {
  var api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root && root.document && root.SXA) api.mount(root);
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";
  var OPTS = [
    { v: "both", t: "Everything", d: "Burst signals and the normal bot signals." },
    { v: "burst", t: "Burst only", d: "Only burst signals." },
    { v: "bot", t: "Bot signals only", d: "The normal strategy signals, no burst." }
  ];
  var STATUS = { pending: "waiting", claimed: "sending", sent: "sent", failed: "failed", expired: "too late, not sent", dropped: "group switched off" };
  var POLL = 20000;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function why(e, d) { return (e && e.message) ? String(e.message) : d; }
  function validSrc(v) { for (var i = 0; i < OPTS.length; i++) if (OPTS[i].v === v) return v; return ""; }
  function two(n) { return (n < 10 ? "0" : "") + n; }
  function when(t, now) {
    var d = new Date(t * 1000), n = new Date((now || Date.now() / 1000) * 1000), hm = two(d.getHours()) + ":" + two(d.getMinutes());
    return d.toDateString() === n.toDateString() ? hm : two(d.getDate()) + "/" + two(d.getMonth() + 1) + " " + hm;
  }

  /* controller: env = {get() -> Promise<status>, save(body) -> Promise<status>, test(jid) -> Promise<{message}>, toast(text), onChange()}
     Changes are kept as P (only what differs from the server) and sent together with Save. A refresh never overwrites them. */
  function make(env) {
    var S = { d: null, P: { groups: {} }, busy: false, msg: "", loaded: false };
    function ping() { if (env.onChange) env.onChange(); }
    function same(a, b) { return a === b; }
    function has(P) { return P.on !== undefined || P.sources !== undefined || Object.keys(P.groups).length > 0; }
    function prune() {                                     /* drop any pending change that now equals the server's value */
      var d = S.d; if (!d) return;
      if (S.P.on !== undefined && same(S.P.on, !!d.on)) delete S.P.on;
      if (S.P.sources !== undefined && same(S.P.sources, d.sources)) delete S.P.sources;
      var known = {}; (d.groups || []).forEach(function (g) { known[g.jid] = !!g.on; });
      Object.keys(S.P.groups).forEach(function (j) { if (!(j in known) || known[j] === S.P.groups[j]) delete S.P.groups[j]; });
    }
    var me = {
      state: function () {
        var d = S.d || {}, P = S.P;
        var groups = (d.groups || []).map(function (g) { return { jid: g.jid, name: g.name, size: g.size, on: g.jid in P.groups ? P.groups[g.jid] : !!g.on }; });
        return { loaded: S.loaded, msg: S.msg, busy: S.busy, dirty: has(P), key_set: !!d.key_set, key_short: !!d.key_short, online: !!d.online, on: P.on !== undefined ? P.on : !!d.on, sources: P.sources !== undefined ? P.sources : (validSrc(d.sources) || "both"),
                 groups: groups, on_count: groups.filter(function (g) { return g.on; }).length, log: d.log || [], last_24h: d.last_24h || {} };
      },
      load: function () {
        return env.get().then(function (j) { S.d = j || {}; S.loaded = true; S.msg = ""; prune(); }, function (e) { if (!S.loaded) S.msg = "Could not load. " + why(e, ""); }).then(ping);
      },
      setMaster: function (v) { if (S.busy || !S.loaded) return false; S.P.on = !!v; prune(); S.msg = ""; ping(); return true; },
      setSource: function (v) { if (S.busy || !S.loaded || !validSrc(v)) return false; S.P.sources = v; prune(); S.msg = ""; ping(); return true; },
      toggle: function (jid, v) {
        if (S.busy || !S.loaded || !S.d || !(S.d.groups || []).some(function (g) { return g.jid === jid; })) return false;
        S.P.groups[jid] = !!v; prune(); S.msg = ""; ping(); return true;
      },
      save: function () {
        if (S.busy || !S.loaded || !has(S.P)) return Promise.resolve(false);
        var body = {}; if (S.P.on !== undefined) body.on = S.P.on; if (S.P.sources !== undefined) body.sources = S.P.sources;
        if (Object.keys(S.P.groups).length) { body.groups = {}; Object.keys(S.P.groups).forEach(function (j) { body.groups[j] = S.P.groups[j]; }); }
        S.busy = true; S.msg = ""; ping();
        return env.save(body).then(function (j) { S.d = j || S.d; S.P = { groups: {} }; S.busy = false; if (env.toast) env.toast("WhatsApp settings saved"); ping(); return true; },
          function (e) { S.busy = false; S.msg = why(e, "Not saved."); ping(); return false; });
      },
      test: function (jid) {
        if (S.busy || !S.loaded) return Promise.resolve(false);
        return env.test(jid).then(function (j) { if (env.toast) env.toast((j && j.message) || "Test queued."); return true; }, function (e) { S.msg = why(e, "Test not sent."); ping(); return false; });
      },
      refresh: function () { return (S.busy ? Promise.resolve() : me.load()); }
    };
    return me;
  }

  function html(s, now) {
    var h = '<h3 style="margin:8px 0 0">WhatsApp groups</h3>';
    h += '<p class="note">The bot\'s own WhatsApp number sends each signal to the groups you switch on. In a group, the bot number can also type <b>.start signals</b> or <b>.stop signals</b>.</p>';
    if (!s.loaded) return h + '<p class="note">' + esc(s.msg || "Loading...") + "</p>";
    h += '<p class="note"><span class="chip ' + (s.online ? "ok" : "") + '">' + (s.online ? "Bridge online" : "Bridge offline") + "</span> ";
    h += !s.key_set ? (s.key_short ? 'The <b>WA_BRIDGE_KEY</b> on the server is too short. Use at least 16 characters (a long random text) in Render > Environment, put the same text in the bridge, then redeploy.' : 'The server has no <b>WA_BRIDGE_KEY</b> yet. Add it in Render > Environment (a long random text of at least 16 characters), put the same text in the bridge, then redeploy.') : s.online ? "Waiting messages: " + (s.last_24h.pending || 0) + ". Sent in the last 24 hours: " + (s.last_24h.sent || 0) + "." : "The bridge program is not running or cannot reach the server. Nothing is sent until it is online.";
    h += "</p>";
    h += '<label class="note" style="display:flex;gap:8px;align-items:center;font-weight:800"><input type="checkbox" data-master="1"' + (s.on ? " checked" : "") + (s.busy ? " disabled" : "") + "> Send signals to WhatsApp groups</label>";
    OPTS.forEach(function (o) {
      h += '<label class="note" style="display:flex;gap:8px;align-items:flex-start;margin:6px 0"><input type="radio" name="wasrc" data-src="' + o.v + '"' + (s.sources === o.v ? " checked" : "") + (s.busy ? " disabled" : "") + '> <span><b>' + esc(o.t) + "</b><br>" + esc(o.d) + "</span></label>";
    });
    h += '<p class="note" style="font-weight:800;margin-top:10px">Groups the bot number is in (' + s.on_count + " switched on)</p>";
    if (!s.groups.length) h += '<p class="note">No groups yet. Start the bridge and it lists them here. You can also type .start signals in a group from the bot number.</p>';
    s.groups.forEach(function (g) {
      h += '<div class="jrow" style="align-items:center;justify-content:space-between;gap:8px"><label class="note" style="display:flex;gap:8px;align-items:center;margin:0"><input type="checkbox" data-g="' + esc(g.jid) + '"' + (g.on ? " checked" : "") + (s.busy ? " disabled" : "") + "> <span><b>" + esc(g.name) + "</b>" + (g.size ? " · " + esc(g.size) + " people" : "") + '</span></label><button type="button" class="btn" data-t="' + esc(g.jid) + '"' + (s.busy ? " disabled" : "") + ">Test</button></div>";
    });
    if (s.msg) h += '<p class="note" style="color:var(--bad)">' + esc(s.msg) + "</p>";
    h += '<div class="jrow"><button type="button" class="btn primary" data-save="1"' + (s.busy || !s.dirty ? " disabled" : "") + ">Save</button></div>";
    h += '<p class="note" style="font-weight:800;margin-top:10px">What was sent</p>';
    if (!s.log.length) return h + '<p class="note">Nothing yet.</p>';
    s.log.slice(0, 12).forEach(function (r) {
      var side = r.side === "buy" ? "BUY" : r.side === "sell" ? "SELL" : "TEST";
      h += '<div class="note" style="border-top:1px solid var(--surface2);padding:4px 0"><b>' + side + (r.symbol ? " " + esc(r.symbol) : "") + "</b> · " + (r.src === "burst" ? "burst" : r.src === "bot" ? "bot" : "") + (r.src === "burst" || r.src === "bot" ? " · " : "") + esc(r.group) + " · " + esc(STATUS[r.status] || r.status) + (r.status === "failed" && r.err ? " (" + esc(r.err) + ")" : "") + " · " + esc(when(r.t, now)) + "</div>";
    });
    return h;
  }

  function mount(w) {
    var doc = w.document;
    function attach(box) {
      var timer = 0;
      var c = make({
        get: function () { return w.SXA.api("/api/admin/wa"); },
        save: function (b) { return w.SXA.api("/api/admin/wa", { method: "POST", body: b }); },
        test: function (jid) { return w.SXA.api("/api/admin/wa/test", { method: "POST", body: { jid: jid } }); },
        toast: function (t) { if (w.sxToast) w.sxToast(t); },
        onChange: function () { if (box.isConnected !== false) box.innerHTML = html(c.state()); }
      });
      box.addEventListener("click", function (e) {
        var t = e && e.target; if (!t || !t.closest) return;
        var m = t.closest("[data-master]"), s = t.closest("[data-src]"), g = t.closest("[data-g]"), ts = t.closest("[data-t]"), sv = t.closest("[data-save]");
        if (m) c.setMaster(!!m.checked); else if (s) c.setSource(s.getAttribute("data-src")); else if (g) c.toggle(g.getAttribute("data-g"), !!g.checked);
        else if (ts) c.test(ts.getAttribute("data-t")); else if (sv) c.save();
      });
      box.innerHTML = html(c.state()); c.load();
      if (typeof w.setInterval === "function") timer = w.setInterval(function () { if (box.isConnected === false) { w.clearInterval(timer); return; } if (!doc.hidden) c.refresh(); }, POLL);
    }
    function look() { var box = doc.getElementById("aWa"); if (box && !box.getAttribute("data-wa")) { box.setAttribute("data-wa", "1"); attach(box); } }
    if (typeof w.MutationObserver === "function") new w.MutationObserver(look).observe(doc.body || doc.documentElement, { childList: true, subtree: true });
    look();
    return { look: look };
  }
  return { make: make, mount: mount, html: html, when: when, OPTS: OPTS, STATUS: STATUS };
});

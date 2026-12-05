/* PM2: Admin panel card "Phone mode: which signals to send". The owner chooses what the people on Phone mode receive:
   Everything, Burst only, or the normal bot signals only (no burst). It reads and saves the setting phone_sources through POST /api/admin/settings
   (the same route as the other admin cards; the server checks the value and only an admin can call it). Nothing else is sent or stored here.
   The panel is built as one string in index.html, so this file waits for the empty <div id="aPhone"> to appear and fills it (each time the panel is opened). */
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
  function valid(v) { for (var i = 0; i < OPTS.length; i++) if (OPTS[i].v === v) return v; return ""; }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function why(e) { return (e && e.message) ? String(e.message) : "Not saved."; }

  /* controller: env = {get() -> Promise<settings>, set(value) -> Promise<settings>, toast(text), onChange()} */
  function make(env) {
    var S = { cur: "", pick: "", busy: false, msg: "", loaded: false };
    function ping() { if (env.onChange) env.onChange(); }
    var me = {
      state: function () { return { cur: S.cur, pick: S.pick, busy: S.busy, msg: S.msg, loaded: S.loaded, dirty: !!S.cur && S.pick !== S.cur }; },
      load: function () {
        S.msg = "";
        return env.get().then(function (j) { var v = valid(j && j.phone_sources) || "both"; S.cur = v; S.pick = v; S.loaded = true; }, function (e) { S.msg = "Could not load. " + why(e); }).then(ping);
      },
      choose: function (v) { if (S.busy || !valid(v) || !S.cur) return false; S.pick = v; S.msg = ""; ping(); return true; },
      save: function () {
        if (S.busy || !S.cur || S.pick === S.cur) return Promise.resolve(false);
        S.busy = true; S.msg = ""; ping(); var want = S.pick;
        return env.set(want).then(function (j) {
          var v = valid(j && j.phone_sources) || want; S.cur = v; S.pick = v; S.busy = false; if (env.toast) env.toast("Phone mode signals: " + label(v)); ping(); return true;
        }, function (e) { S.busy = false; S.msg = why(e); ping(); return false; });
      }
    };
    return me;
  }
  function label(v) { for (var i = 0; i < OPTS.length; i++) if (OPTS[i].v === v) return OPTS[i].t; return v; }

  function html(s) {
    var h = '<h3 style="margin:8px 0 0">Phone mode: which signals to send</h3>';
    h += '<p class="note">Choose what the people on Phone mode receive, as a notification and in their list. It changes at once. Signals they already took stay in their list so they can log the result.</p>';
    if (!s.loaded) return h + '<p class="note">' + esc(s.msg || "Loading...") + "</p>";
    OPTS.forEach(function (o) {
      h += '<label class="note" style="display:flex;gap:8px;align-items:flex-start;margin:6px 0"><input type="radio" name="phsrc" data-v="' + o.v + '"' + (s.pick === o.v ? " checked" : "") + (s.busy ? " disabled" : "") + '> <span><b>' + esc(o.t) + "</b><br>" + esc(o.d) + "</span></label>";
    });
    if (s.msg) h += '<p class="note" style="color:var(--bad)">' + esc(s.msg) + "</p>";
    return h + '<div class="jrow"><button type="button" class="btn primary" data-save="1"' + (s.busy || !s.dirty ? " disabled" : "") + ">Save</button></div>";
  }

  function mount(w) {
    var doc = w.document;
    function attach(box) {
      var c = make({
        get: function () { return w.SXA.api("/api/admin/settings", { method: "POST", body: {} }); },
        set: function (v) { return w.SXA.api("/api/admin/settings", { method: "POST", body: { phone_sources: v } }); },
        toast: function (t) { if (w.sxToast) w.sxToast(t); },
        onChange: function () { if (box.isConnected !== false) box.innerHTML = html(c.state()); }
      });
      box.addEventListener("click", function (e) {
        var t = e && e.target; if (!t || !t.closest) return;
        var r = t.closest("[data-v]"), sv = t.closest("[data-save]");
        if (r) c.choose(r.getAttribute("data-v")); else if (sv) c.save();
      });
      box.innerHTML = html(c.state()); c.load();
    }
    function look() { var box = doc.getElementById("aPhone"); if (box && !box.getAttribute("data-ph")) { box.setAttribute("data-ph", "1"); attach(box); } }
    if (typeof w.MutationObserver === "function") new w.MutationObserver(look).observe(doc.body || doc.documentElement, { childList: true, subtree: true });
    look();
    return { look: look };
  }
  return { make: make, mount: mount, html: html, OPTS: OPTS, valid: valid };
});

/* CH8 (section 2): saved chats on the page. History list, Clear all, and your last chat comes back when you open the Chat tab.
   The controller (make) has no page code in it, so node tests can run it with fakes. The words are always written with textContent, never as HTML.
   Server: /api/chat/saved (backend/chatsave.py). Only the typed words and the answers are saved: chat_net.js keeps no attachments. Nothing is kept in browser storage.
   chat_net.js calls window.sxChat.saved(full) after each finished answer; chat.js gives window.sxChat.busy(); chat_net.js gives history() and setHist(). */
(function () {
  "use strict";

  function make(env) {
    var id = null, gen = 0, pending = null, inflight = Promise.resolve(), S = {};
    var WAIT = "Wait for the answer to finish first.";
    function busy() { return !!(env.chat.busy && env.chat.busy()); }

    function pump() {                                   /* one save at a time; the newest waiting copy goes next */
      if (!pending || S._saving) return;
      var f = pending, g = gen; pending = null; S._saving = true;
      inflight = env.http("POST", "/api/chat/saved", { id: id, messages: f }).then(function (r) {
        if (r && r.ok && r.j && typeof r.j.id === "string" && g === gen) id = r.j.id;          /* a New chat in between: the old answer must not claim the new chat */
      }, function () {}).then(function () { S._saving = false; pump(); });
    }
    S.saved = function (full) { if (full && full.length) { pending = full.slice(); pump(); } };
    S.reset = function () { gen++; id = null; pending = null; };
    S.id = function () { return id; };

    S.list = function () {
      return env.http("GET", "/api/chat/saved").then(function (r) { return r && r.ok && r.j && Array.isArray(r.j.chats) ? r.j.chats : null; }, function () { return null; });
    };
    S.open = function (cid, onlyIfEmpty) {
      if (busy()) return Promise.resolve({ error: WAIT });
      return env.http("GET", "/api/chat/saved/" + encodeURIComponent(cid)).then(function (r) {
        if (!r || !r.ok || !r.j || !Array.isArray(r.j.messages)) return { error: "That chat could not be opened." };
        if (busy() || (onlyIfEmpty && env.chat.history().length)) return { skipped: true };          /* the person already started typing: leave their chat alone */
        env.chat.reset(); S.reset();
        r.j.messages.forEach(function (m) { if (m && typeof m.content === "string") env.chat.add(m.role === "user" ? "me" : "bot", m.content); });
        env.chat.setHist(r.j.messages); id = String(r.j.id || cid);
        return { ok: true };
      }, function () { return { error: "No connection. Try again." }; });
    };
    S.restore = function () {
      if (busy() || env.chat.history().length) return Promise.resolve(false);
      return S.list().then(function (l) { return l && l.length ? S.open(l[0].id, true) : null; }).then(function (r) { return !!(r && r.ok); });
    };
    S.del = function (cid) {
      var cur = cid === id;
      if (cur && busy()) return Promise.resolve({ error: WAIT });
      if (cur) { gen++; pending = null; }
      return inflight.then(function () { return env.http("DELETE", "/api/chat/saved/" + encodeURIComponent(cid)); }).then(function (r) {
        if (!r || !r.ok) return { error: "Could not delete that chat." };
        if (cur) { env.chat.reset(); S.reset(); }
        return { ok: true, current: cur };
      }, function () { return { error: "No connection. Nothing was deleted." }; });
    };
    S.clear = function () {
      if (busy()) return Promise.resolve({ error: WAIT });
      gen++; pending = null;                                    /* nothing waiting may bring a chat back after the delete */
      return inflight.then(function () { return env.http("DELETE", "/api/chat/saved"); }).then(function (r) {
        if (!r || !r.ok) return { error: "Could not clear. Nothing was deleted." };
        env.chat.reset(); S.reset();
        return { ok: true, removed: (r.j && r.j.removed) || 0 };
      }, function () { return { error: "No connection. Nothing was deleted." }; });
    };
    return S;
  }

  var API = { make: make };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window === "undefined" || typeof document === "undefined" || !window.sxChat || !window.SXA) return;

  /* ---------------- the page ---------------- */
  var CSS = [
    ".cx-sv{display:flex;gap:8px;align-items:center;flex-wrap:wrap;padding:0 0 6px}",
    ".cx-sv button{border:0;background:none;color:var(--muted);font-weight:800;font-size:13px;padding:6px 10px;border-radius:999px}",
    ".cx-sv button:active{background:var(--surface2)}",
    ".cx-sv button.cx-danger{color:var(--fg)}",
    ".cx-svmsg{color:var(--muted);font-weight:700;font-size:13px}",
    ".cx-hist{display:grid;gap:6px;margin:0 0 10px;padding:10px;border:2px solid var(--line);border-radius:18px;background:var(--surface)}",
    ".cx-hist[hidden]{display:none}",
    ".cx-hrow{display:flex;align-items:center;gap:6px;min-width:0}",
    ".cx-hrow .cx-ho{flex:1;min-width:0;text-align:left;border:0;background:var(--surface2);color:var(--fg);font:inherit;font-weight:800;padding:9px 12px;border-radius:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
    ".cx-hrow small{color:var(--muted);font-weight:700;white-space:nowrap}",
    ".cx-hrow .cx-hx{flex:none;border:0;background:none;color:var(--muted);font-weight:900;padding:6px 10px;border-radius:999px}",
    ".cx-hnone{color:var(--muted);font-weight:700;padding:4px 2px}"
  ].join("\n");
  var st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);

  function http(method, path, body) {
    return window.SXA.token().then(function (t) {
      var h = {}; if (t) h.Authorization = "Bearer " + t; if (body) h["Content-Type"] = "application/json";
      return fetch(path, { method: method, headers: h, body: body ? JSON.stringify(body) : undefined });
    }).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, status: r.status, j: j }; }); });
  }
  var sx = window.sxChat, ctl = make({ http: http, chat: { busy: function () { return sx.busy ? sx.busy() : false; }, history: function () { return sx.history ? sx.history() : []; }, reset: function () { sx.reset(); }, add: function (r, t) { return sx.add(r, t); }, setHist: function (m) { if (sx.setHist) sx.setHist(m); } } });
  sx.saved = ctl.saved;
  var prevReset = sx.onReset; sx.onReset = function () { if (prevReset) prevReset(); ctl.reset(); };          /* New chat = the next answer starts a new saved chat */

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
  var cx = document.getElementById("cx"); if (!cx) return;
  var bar = el("div", "cx-sv"), bH = el("button", "", "History"), bC = el("button", "cx-danger", "Clear all"), msg = el("span", "cx-svmsg"), panel = el("div", "cx-hist");
  bH.type = bC.type = "button"; panel.hidden = true; msg.setAttribute("role", "status");
  bar.appendChild(bH); bar.appendChild(bC); bar.appendChild(msg); cx.insertBefore(panel, cx.firstChild); cx.insertBefore(bar, cx.firstChild);
  var armed = 0, tm = null;
  function say(t) { msg.textContent = t || ""; if (t) { clearTimeout(tm); tm = setTimeout(function () { msg.textContent = ""; }, 4000); } }
  function disarm() { armed = 0; bC.textContent = "Clear all"; }
  function when(s) { try { return new Date(s * 1000).toLocaleDateString(); } catch (e) { return ""; } }

  function fill(chats) {
    panel.textContent = "";
    if (!chats) { panel.appendChild(el("div", "cx-hnone", "Could not load your chats. Try again.")); return; }
    if (!chats.length) { panel.appendChild(el("div", "cx-hnone", "No saved chats yet. Your chats are saved after each answer.")); return; }
    chats.forEach(function (c) {
      var row = el("div", "cx-hrow"), o = el("button", "cx-ho", c.title || "Chat"), d = el("small", "", when(c.upd)), x = el("button", "cx-hx", "\u2715");
      o.type = x.type = "button"; x.setAttribute("aria-label", "Delete this chat");
      o.addEventListener("click", function () { ctl.open(c.id).then(function (r) { if (r.ok) { panel.hidden = true; say(""); } else say(r.error || ""); }); });
      x.addEventListener("click", function () { ctl.del(c.id).then(function (r) { if (r.ok) { row.remove(); if (!panel.querySelector(".cx-hrow")) fill([]); } else say(r.error || ""); }); });
      row.appendChild(o); row.appendChild(d); row.appendChild(x); panel.appendChild(row);
    });
  }
  bH.addEventListener("click", function () {
    disarm(); if (!panel.hidden) { panel.hidden = true; return; }
    panel.hidden = false; panel.textContent = ""; panel.appendChild(el("div", "cx-hnone", "Loading...")); ctl.list().then(fill);
  });
  bC.addEventListener("click", function () {
    if (!armed) { armed = 1; bC.textContent = "Tap again to delete all"; setTimeout(disarm, 4000); return; }          /* two taps: one tap can not wipe everything */
    disarm(); ctl.clear().then(function (r) { if (r.ok) { panel.hidden = true; say("All saved chats deleted."); } else say(r.error || ""); });
  });

  /* who is signed in: a new person on this phone never sees the last person's chat; the last chat of the person comes back once per sign-in */
  var who = "", restored = false;
  function watch() {
    var u; try { u = window.SXA.user(); } catch (e) { u = null; }
    var key = u && u.verified ? String(u.uid || u.id || u.email || u.name || "u") : "";
    if (key !== who) { if (who) { sx.reset(); panel.hidden = true; panel.textContent = ""; say(""); } who = key; restored = false; }
    if (who && !restored && location.hash === "#chat") { restored = true; ctl.restore(); }
  }
  setInterval(watch, 1500); window.addEventListener("hashchange", watch); watch();
})();

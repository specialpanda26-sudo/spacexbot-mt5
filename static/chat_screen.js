/* CH12: Share screen inside the chat.
   The "+" menu item "Share screen" (CH2) calls window.sxChat.shareScreen. This file defines it and starts the EXISTING screen assistant (static/screen.js, window.SXSC).
   Nothing new is sent anywhere: no fetch, no storage, no key here. screen.js sends one picture to POST /api/screen/read (plan, switch and daily cap are checked by the server),
   and tells this page with the window event "sxscreen" {type: start | scan | read | err | fail | stop, ...}. This file only shows the words in the chat.
   Rules: a bar above the box shows while sharing (Read now, Stop sharing); a read becomes ONE bot bubble (the same read twice in a row is not repeated);
   the bubbles are display only (they are not part of the conversation the model sees, are not saved, and are not read aloud); nothing is ever placed from here;
   after MAX_POSTS bubbles in one share the sharing stops by itself; a sign-in or plan problem is said in plain words and nothing starts. */
(function (root, factory) {
  var api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root && root.document && root.sxChat) api.mount(root);
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";
  var MAX_POSTS = 30;                                   /* bubbles in one share; then it stops (the daily cap still applies on the server) */
  var SAY = {
    start: "Sharing started. I read your screen about every 20 seconds and tell you what the bot thinks. It is a read, not advice, and nothing is traded from here. Everything on the shared screen goes to the AI service, so close private screens first.",
    native: "The screen bubble is on. Open your MT5 app and tap the bubble to read the chart. The answer shows in the bubble.",
    stop: "Screen sharing stopped. Nothing more is sent.",
    limit: "I stopped sharing after " + MAX_POSTS + " reads in this chat. Tap + then Share screen to start again.",
    missing: "Share screen is not available on this page. Reload the app and try again.",
    already: "You are already sharing your screen. Use Stop sharing above the message box."
  };

  /* the words of one read: headline, the sentence, then the plain facts (same helpers as the Bot tab card) */
  function words(sc, d) {
    if (!sc || typeof sc.pick !== "function") return "";
    var v = sc.pick({ kind: "read", read: d && d.read, bot: d && d.bot }) || {}, o = [];
    if (v.head) o.push(String(v.head));
    if (v.say) o.push(String(v.say));
    var ls = typeof sc.lines === "function" ? sc.lines(d && d.read, d && d.bot) : [];
    (ls || []).forEach(function (x) { o.push(String(x)); });
    if (d && typeof d.used === "number" && typeof d.cap === "number") o.push(d.used + " of " + d.cap + " reads used today.");
    return o.join("\n");
  }

  /* controller: env = {chat: {add}, sc: window.SXSC, bar: {show(bool, native), busy(bool)}} */
  function make(env) {
    var on = false, mine = false, last = "", posts = 0, native = false;          /* mine = it was started from the chat (a share started on the Bot tab stays on the Bot tab) */
    function seen() { return !env.visible || env.visible(); }
    function post(t) { if (t) { try { env.chat.add("bot", t); } catch (e) {} } }
    function bar(show, busy) { try { env.bar.show(show, native); if (env.bar.busy) env.bar.busy(!!busy); } catch (e) {} }
    var me = {
      sharing: function () { return on; },
      posts: function () { return posts; },
      start: function () {                                 /* the + menu item */
        var sc = env.sc;
        if (!sc || typeof sc.start !== "function") { post(SAY.missing); return false; }
        if (on) { post(SAY.already); return false; }
        mine = true;
        var why = sc.start();                              /* "" = started (or starting), else the plain reason */
        if (why) { mine = false; post(why); return false; }
        return true;
      },
      stop: function () { if (env.sc && env.sc.stop) env.sc.stop(); },
      now: function () { if (env.sc && env.sc.now) env.sc.now(); },
      onEvent: function (d) {
        d = d || {}; var t = d.type;
        if (!mine) return;                                 /* not ours */
        if (t === "start") { on = true; last = ""; posts = 0; native = !!d.native; bar(true, false); post(native ? SAY.native : SAY.start); }
        else if (t === "scan") { if (on) bar(true, true); }
        else if (t === "read") {
          if (!on) return; bar(true, false);
          if (!seen()) return;                             /* another tab is open: the Bot tab card shows it, the chat does not jump */
          var w = words(env.sc, d);
          if (w && w !== last) {
            last = w; post(w); posts++;
            if (posts >= MAX_POSTS) { post(SAY.limit); me.stop(); }
          }
        }
        else if (t === "err") {
          if (!on) return; bar(true, false);
          if (!seen()) return;
          var e = String(d.text || "Something went wrong. Try again in a moment.");
          if (e !== last) { last = e; post(e); }
        }
        else if (t === "fail") { on = false; mine = false; bar(false, false); post(String(d.text || "Could not start screen sharing.")); }
        else if (t === "stop") { if (!on) return; on = false; mine = false; native = false; bar(false, false); post(SAY.stop); }
      },
      reset: function () { last = ""; }                    /* New chat: the next read may be posted again */
    };
    return me;
  }

  function mount(w) {
    var doc = w.document, sx = w.sxChat, tools = sx && (sx.tools || doc.getElementById("cxTools"));
    if (!sx || !tools) return null;
    function el(tag, cls, text) { var e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
    var CSS = [
      ".cx-sc{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:0 0 6px;padding:8px 12px;border:2px solid var(--sky);border-radius:999px;background:var(--sky-soft);font-weight:800;min-width:0}",
      ".cx-sc[hidden]{display:none}",
      ".cx-sc span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}",
      ".cx-sc div{display:flex;gap:6px;flex:none}",
      ".cx-sc button{flex:none;border:0;font:inherit;font-weight:800;padding:6px 12px;border-radius:999px;background:var(--surface);color:var(--fg)}",
      ".cx-sc button:disabled{opacity:.5}",
      "@media (prefers-reduced-motion:no-preference){.cx-sc.busy span{animation:cxscpu 1.4s ease-in-out infinite}@keyframes cxscpu{50%{opacity:.5}}}"
    ].join("\n");
    var sty = doc.createElement("style"); sty.id = "ch12"; sty.textContent = CSS; doc.head.appendChild(sty);

    var strip = el("div", "cx-sc"), label = el("span", "", "Sharing your screen"), box = el("div"), now = el("button", "", "Read now"), off = el("button", "", "Stop sharing");
    strip.hidden = true; strip.setAttribute("role", "status"); now.type = "button"; off.type = "button";
    box.appendChild(now); box.appendChild(off); strip.appendChild(label); strip.appendChild(box);
    var cx = doc.getElementById("cx"), cb = cx && cx.querySelector && cx.querySelector(".cx-bar");
    if (cb) cb.insertBefore(strip, cb.firstChild);          /* inside the composer bar, so it moves with it */

    var ctl = make({
      chat: sx, sc: w.SXSC, visible: function () { return w.location.hash === "#chat"; },
      bar: {
        show: function (v, native) { strip.hidden = !v; now.hidden = !!native; label.textContent = native ? "Screen bubble is on" : "Sharing your screen"; if (!v) strip.className = "cx-sc"; },
        busy: function (b) { strip.className = b ? "cx-sc busy" : "cx-sc"; now.disabled = !!b; }
      }
    });
    now.addEventListener("click", function () { ctl.now(); });
    off.addEventListener("click", function () { ctl.stop(); });
    w.addEventListener("sxscreen", function (e) { ctl.onEvent(e && e.detail); });
    var prev = sx.onReset; sx.onReset = function () { if (typeof prev === "function") prev(); ctl.reset(); };
    sx.shareScreen = function () { ctl.start(); };          /* chat_attach.js calls this from the + menu */
    sx.screen = { sharing: ctl.sharing, stop: ctl.stop };
    return ctl;
  }

  return { make: make, words: words, mount: mount, MAX_POSTS: MAX_POSTS, SAY: SAY };
});

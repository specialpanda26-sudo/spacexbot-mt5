/* Section SC2: "Screen assistant" card (Bot tab) with the talking panel.
   The person presses Watch, shares one browser tab or window, and every ~20 s (or on "Read now") ONE picture goes to POST /api/screen/read.
   The server's AI only READS the chart; the bot answers in words. The page shows the site's cartoon for each situation.
   SC2 places nothing and saves nothing: Explain level only (Suggest = SC4, Auto = SC5, both shown as "soon").
   The picture lives in one local variable, is sent, and is dropped. It is never put in storage, a log or the page. */
(function () {
  "use strict";
  var EVERY = 20000, MAXSIDE = 1280, MAXB64 = 780000;
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  /* ---- pure helpers (the test runs these in node) ---- */
  function fit(w, h) {                       /* size to send: long side at most MAXSIDE, never bigger than the source */
    w = +w || 0; h = +h || 0; if (w < 1 || h < 1) return null;
    var k = Math.min(1, MAXSIDE / Math.max(w, h));
    return { w: Math.max(1, Math.round(w * k)), h: Math.max(1, Math.round(h * k)) };
  }
  function nums(a) { return (Array.isArray(a) ? a : []).filter(function (x) { return typeof x === "number" && isFinite(x); }).slice(0, 4).join(", "); }
  function pick(r) {                         /* r = {kind: idle|scan|read|err, read, bot, status, text} -> {pic, head, say, tone} */
    r = r || { kind: "idle" };
    if (r.kind === "scan") return { pic: "eye", head: "Looking at your chart...", say: "Hold on. I am reading the chart and asking the bot what it thinks.", tone: "info" };
    if (r.kind === "err") {
      var s = r.status, t = r.text || "Something went wrong. Try again in a moment.";
      if (s === 429) return { pic: "wait", head: "One moment", say: t, tone: "watch" };
      if (s === 402) return { pic: "coin", head: "You need an active plan", say: t, tone: "watch" };
      if (s === 403) return { pic: "off", head: "The screen assistant is off", say: t, tone: "stop" };
      return { pic: "cx", head: "I could not read it this time", say: t, tone: "stop" };
    }
    if (r.kind === "read") {
      var rd = r.read || {}, b = r.bot;
      if (!rd.readable) return { pic: "off", head: "I could not read this chart", say: (rd.note || "Show one market with its name and price on the screen, then try again."), tone: "stop" };
      if (!b) return { pic: "wait", head: "I read the chart", say: rd.note || "", tone: "info" };
      var c = b.code, say = b.text || "";
      if (c === "agree") return { pic: "ok", head: "I see a possible trade.", say: say, tone: "ok" };
      if (c === "blocked") return { pic: /weekend|Friday|rests/i.test(say) ? "sleep" : "shield", head: "I see a setup, but I cannot trade right now.", say: say, tone: "watch" };
      if (c === "disagree") return { pic: "wait", head: "We do not agree, so I stay out.", say: say, tone: "watch" };
      if (c === "no_setup") return { pic: "wait", head: "Nothing to trade here yet.", say: say, tone: "info" };
      if (c === "bot_only") return { pic: "wait", head: "The bot sees a setup.", say: say, tone: "watch" };
      return { pic: "wait", head: "I can only give you the AI read.", say: say, tone: "info" };      /* no_data and anything new */
    }
    return { pic: "eye", head: "Show me a chart.", say: "Press Watch and share the tab with your chart. I will read it and tell you what the bot thinks.", tone: "info" };
  }
  function lines(read, bot) {                /* plain-word facts under the bubble */
    var o = [];
    if (!read || !read.readable) return o;
    var m = [];
    if (read.symbol) m.push("Market: " + read.symbol);
    if (read.timeframe && read.timeframe !== "unknown") m.push("Timeframe: " + read.timeframe);
    if (read.trend && read.trend !== "unclear") m.push("Trend: " + read.trend);
    if (m.length) o.push(m.join(" · "));
    var sp = nums(read.support), rs = nums(read.resistance);
    if (sp || rs) o.push((sp ? "Support near " + sp + ". " : "") + (rs ? "Resistance near " + rs + "." : ""));
    if (Array.isArray(read.patterns) && read.patterns.length) o.push("Patterns: " + read.patterns.slice(0, 5).join(", "));
    if (read.bias === "buy" || read.bias === "sell") o.push("The AI leans " + read.bias + ".");
    var g = bot && bot.signal;
    if (g) o.push("The bot's own plan: " + g.side + " near " + g.entry + ", stop loss " + g.sl + ", target " + g.tp + (g.strategy_name ? " (" + g.strategy_name + ")" : "") + ".");
    var z = g && bot.code === "agree" && bot.size;          /* PH3 Suggest: a lot size for THIS person's balance and risk */
    if (z) o.push(typeof z.lots === "number" ? "Suggested size: " + z.lots + " lot (risks about $" + z.risk_usd + ", aims for about $" + z.win_usd + "). Assumes a USD account. Check it in your MT5 order screen." : String(z.why || "No lot size right now."));
    return o;
  }
  window.SXSC = { pick: pick, lines: lines, fit: fit, MAXB64: MAXB64, EVERY: EVERY };

  if (!window.SXA) return;
  var vb = document.getElementById("view-bot"); if (!vb) return;
  function me() { try { return SXA.user(); } catch (e) { return null; } }
  function tell(type, extra) {                /* CH12: the Chat tab listens to this event. It carries words and the bot read, never the picture. */
    try { var d = { type: type }; for (var k in (extra || {})) d[k] = extra[k]; window.dispatchEvent(new CustomEvent("sxscreen", { detail: d })); } catch (e) {}
  }

  /* ---- look: the site's classes and variables only ---- */
  var st = document.createElement("style"); st.id = "sc2";
  st.textContent =
    ".sc2p{display:grid;grid-template-columns:104px 1fr;gap:12px;align-items:center}" +
    ".sc2p .ill2{width:104px;height:auto;display:block}" +
    ".sc2say{position:relative;background:var(--surface2);border:1px solid var(--line);border-radius:14px;padding:10px 12px;min-width:0}" +
    ".sc2say:before{content:\"\";position:absolute;left:-7px;top:24px;width:12px;height:12px;background:var(--surface2);border-left:1px solid var(--line);border-bottom:1px solid var(--line);transform:rotate(45deg)}" +
    ".sc2say b{display:block;color:var(--fg)}.sc2say p{margin:4px 0 0;color:var(--muted);overflow-wrap:anywhere}" +
    ".sc2l{margin:10px 0 0;padding:0;list-style:none;display:grid;gap:4px;color:var(--fg);font-size:.9em;overflow-wrap:anywhere}" +
    ".sc2r{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}" +
    "@media (prefers-reduced-motion:no-preference){.sc2dot{animation:sc2pu 1.8s ease-in-out infinite}.ill2 .mg{animation:sc2mg 3.2s ease-in-out infinite;transform-box:fill-box;transform-origin:center}" +
    "@keyframes sc2pu{50%{opacity:.45}}@keyframes sc2mg{0%,100%{transform:translate(0,0)}50%{transform:translate(-14px,6px)}}}";
  document.head.appendChild(st);

  var C = document.createElement("div"); C.className = "card"; C.id = "screenc"; C.hidden = true;
  vb.insertBefore(C, vb.firstChild ? vb.firstChild.nextSibling : null);

  var D = null, R = { kind: "idle" }, WATCH = false, BUSY = false, ERR = "", LH = "", USED = null, CAP = null;
  var STREAM = null, VID = null, TIMER = 0, UID = null, NATIVE = false, TT = 0;

  function canShare() { return !!(navigator.mediaDevices && navigator.mediaDevices.getDisplayMedia); }
  var PLUG = null;
  function plug() {                          /* PH2/SC3c: the Android app's own screen plugin. A page loaded from Render may get only the native bridge, so try three ways (same as live.js) */
    var c = window.Capacitor; if (!(c && c.isNativePlatform && c.isNativePlatform())) return null;
    if (c.Plugins && c.Plugins.SxbScreen) return c.Plugins.SxbScreen;
    if (PLUG) return PLUG;
    if (c.registerPlugin) { try { var r = c.registerPlugin("SxbScreen"); if (r) return (PLUG = r); } catch (e) {} }
    if (c.nativePromise) {                   /* sxb-screen-fallback */
      var call = function (m) { return function (o) { return c.nativePromise("SxbScreen", m, o || {}); }; };
      return (PLUG = { start: call("start"), stop: call("stop"), status: call("status"), setToken: call("setToken") });
    }
    return null;
  }
  function draw() {
    var u = me(), admin = !!(u && u.admin);
    var show = !!(u && u.verified && D && (D.on || admin)); C.hidden = !show; C.style.display = show ? "" : "none";
    var h = "";
    if (show) {
      var plan = !!(D.trade && D.trade.allowed), can = !!D.on && plan;
      var chip = !D.on ? ["stop", "Off"] : !plan ? ["watch", "Plan needed"] : WATCH ? ["ok sc2dot", "Watching"] : ["info", "Ready"];
      var v = pick(R), pic = (window.IL2 && (window.IL2[v.pic] || window.IL2.wait)) || "";
      var ls = lines(R.read, R.bot);
      h = '<div class="card-head"><h2>Screen assistant</h2><span class="chip ' + chip[0] + '">' + chip[1] + "</span></div>" +
        '<div class="sc2p"><div>' + pic + '</div><div class="sc2say"><b>' + esc(v.head) + "</b><p>" + esc(v.say) + "</p></div></div>" +
        (ls.length ? '<ul class="sc2l">' + ls.map(function (x) { return "<li>" + esc(x) + "</li>"; }).join("") + "</ul>" : "") +
        '<div class="sc2r">' +
        (WATCH ? '<button type="button" class="btn" data-a="stop">' + (NATIVE ? "Stop bubble" : "Stop watching") + '</button><button type="button" class="btn primary" data-a="now"' + (BUSY ? " disabled" : "") + (NATIVE ? " hidden" : "") + ">Read now</button>"
               : '<button type="button" class="btn primary" data-a="watch"' + (can ? "" : " disabled") + ">Watch my screen</button>") + "</div>" +
        '<div class="seg" role="group" aria-label="What the screen assistant may do" style="justify-self:start;max-width:100%;overflow-x:auto;margin-top:10px">' +
        '<button type="button" aria-pressed="false" disabled>Explain</button><button type="button" aria-pressed="true" disabled>Suggest</button><button type="button" aria-pressed="false" disabled>Auto · soon</button></div>' +
        (NATIVE ? '<p class="note">The bubble is on. Open your MT5 app, then tap the bubble to read the chart. Android asks you to allow screen sharing each time.</p>' : "") +
        (ERR ? '<p class="err">' + esc(ERR) + "</p>" : "") +
        '<p class="note">This is a read of your screen, not advice. It is the bot, not the AI, that decides whether it could trade, and it places nothing here. ' +
        "Everything you can see on the shared screen goes to the AI service, so close private screens first. The picture is dropped right after the answer.</p>" +
        (USED != null ? '<p class="note">' + esc(USED + " of " + CAP + " reads used today.") + "</p>" : "") +
        (!D.on ? '<p class="note">It is switched off for now.' + (admin ? ' <button type="button" class="btn" data-a="admin1">Switch it on</button>' : "") + "</p>"
               : (admin ? '<p class="note"><button type="button" class="btn" data-a="admin0">Switch it off for everyone</button></p>' : "")) +
        (!plan && D.on ? '<p class="note">Choose a plan to use it. Your plan also unlocks the bot.</p>' : "");
    }
    if (h !== LH) C.innerHTML = LH = h;
  }

  function stop(quiet) {
    var was = WATCH;          /* CH12 */
    clearTimeout(TIMER); TIMER = 0;
    try { if (STREAM) STREAM.getTracks().forEach(function (t) { try { t.onended = null; t.stop(); } catch (e) {} }); } catch (e) {}
    STREAM = null; if (VID) { try { VID.srcObject = null; } catch (e) {} } VID = null; WATCH = false; BUSY = false;
    if (NATIVE) { NATIVE = false; clearInterval(TT); var P0 = plug(); if (P0 && P0.stop) { try { P0.stop(); } catch (e) {} } }
    if (!quiet) draw();
    if (was) tell("stop");          /* CH12 */
  }
  function grab() {                          /* one JPEG as base64, or null. The picture exists only inside this call and the request. */
    if (!VID || !VID.videoWidth) return null;
    var s = fit(VID.videoWidth, VID.videoHeight); if (!s) return null;
    var cv = document.createElement("canvas"); cv.width = s.w; cv.height = s.h;
    var g = cv.getContext("2d"); if (!g) return null; g.drawImage(VID, 0, 0, s.w, s.h);
    var q = [0.7, 0.55, 0.4];
    for (var i = 0; i < q.length; i++) { var d = cv.toDataURL("image/jpeg", q[i]), b = String(d).split(",")[1] || ""; if (b && b.length <= MAXB64) return b; }
    return null;
  }
  function later() { clearTimeout(TIMER); if (WATCH) TIMER = setTimeout(readNow, Math.max(EVERY, ((D && D.gap) || 10) * 1000 + 1000)); }
  function readNow() {
    if (!WATCH || BUSY) return;
    var img = grab();
    if (!img) { ERR = "The shared screen is not ready yet or the picture is too big. Trying again soon."; draw(); later(); return; }
    ERR = ""; BUSY = true; R = { kind: "scan" }; draw(); tell("scan");          /* CH12 */
    SXA.api("/api/screen/read", { method: "POST", body: { context: "trade", image: img } }).then(function (j) {
      img = null; BUSY = false; R = { kind: "read", read: j.read, bot: j.bot }; USED = j.used; CAP = j.cap; draw(); tell("read", { read: j.read, bot: j.bot, used: j.used, cap: j.cap }); later();          /* CH12 */
    }).catch(function (x) {
      img = null; BUSY = false; var s = x && x.status;
      R = { kind: "err", status: s, text: (x && x.message) || "" };
      if (s === 402 || s === 403 || s === 401) stop(true);
      draw(); tell("err", { status: s, text: R.text }); later();          /* CH12 */
    });
  }
  function refreshTok(P) { SXA.token().then(function (n) { if (n && P.setToken) P.setToken({ token: n }); }).catch(function () {}); }   /* sign-in tokens expire: hand over a fresh one */
  function startNative(P) {
    ERR = "";
    SXA.token().then(function (t) {
      if (!t) { ERR = "Please sign in first."; draw(); tell("fail", { text: ERR }); return; }          /* CH12 */
      return P.start({ server: location.origin, token: t, context: "trade" }).then(function () {
        NATIVE = true; WATCH = true; R = { kind: "idle" }; draw(); tell("start", { native: true });          /* CH12 */
        clearInterval(TT); TT = setInterval(function () { refreshTok(P); }, 600000);
      });
    }).catch(function (e) { ERR = (e && e.message) ? String(e.message) : "Could not start the screen bubble."; draw(); tell("fail", { text: ERR }); });          /* CH12 */
  }
  function start() {
    if (WATCH) return;
    var P = plug();
    if (P && P.start) { startNative(P); return; }          /* PH2: in the Android app use the floating bubble, not the browser's screen share */
    if (!canShare()) { ERR = "This browser cannot share the screen. It works in the spaceXBot Android app (install the newest build) or in Chrome, Edge or Firefox on a computer."; draw(); tell("fail", { text: ERR }); return; }          /* CH12 */
    ERR = "";
    navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 1 }, audio: false }).then(function (s) {
      STREAM = s; VID = document.createElement("video"); VID.muted = true; VID.setAttribute("playsinline", ""); VID.srcObject = s;
      try { var p = VID.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
      s.getTracks().forEach(function (t) { t.onended = function () { R = { kind: "idle" }; stop(); }; });
      WATCH = true; R = { kind: "idle" }; draw(); tell("start"); TIMER = setTimeout(readNow, 900);          /* CH12 */
    }).catch(function (e) {
      ERR = (e && e.name === "NotAllowedError") ? "Sharing was cancelled. Nothing was sent." : "Could not start screen sharing.";
      draw(); tell("fail", { text: ERR });          /* CH12 */
    });
  }
  function load() {
    var u = me(); if (!(u && u.verified)) { D = null; if (WATCH) stop(true); draw(); return; }
    if (UID && u.uid !== UID && WATCH) { stop(true); R = { kind: "idle" }; }
    UID = u.uid;
    SXA.api("/api/screen/status").then(function (j) { D = j; draw(); }).catch(function () {});
  }
  function admin(v) {
    SXA.api("/api/admin/settings", { method: "POST", body: { screen_on: v } }).then(function () { if (!+v && WATCH) stop(true); load(); if (window.sxToast) window.sxToast(+v ? "Screen assistant is on" : "Screen assistant is off"); })
      .catch(function (x) { ERR = (x && x.message) || "Could not change the setting."; draw(); });
  }
  C.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button[data-a]"); if (!b || b.disabled) return;
    var a = b.getAttribute("data-a");
    if (a === "watch") start(); else if (a === "stop") { R = { kind: "idle" }; stop(); } else if (a === "now") { clearTimeout(TIMER); readNow(); }
    else if (a === "admin1") admin("1"); else if (a === "admin0") admin("0");
  });
  window.addEventListener("pagehide", function () { if (!NATIVE) stop(true); });          /* the bubble must keep running while MT5 is on top */
  if (document.addEventListener) document.addEventListener("visibilitychange", function () {
    var P = NATIVE ? plug() : null; if (!P || document.hidden) return;
    refreshTok(P);
    if (P.status) P.status().then(function (s) { if (s && s.running === false) { NATIVE = false; WATCH = false; clearInterval(TT); R = { kind: "idle" }; draw(); } }).catch(function () {});
  });
  load(); setInterval(load, 60000); setTimeout(load, 2500);
  /* CH12: what the Chat tab's Share screen button uses. Same gate as the Bot tab button; the server still checks plan, switch and daily cap on every read. */
  window.SXSC.why = function () {          /* "" = may start, else the plain reason */
    var u = me(); if (!(u && u.verified)) return "Please sign in and verify your account first.";
    if (!D) return "Still loading. Try again in a moment.";
    if (!D.on) return "The screen assistant is switched off for now.";
    if (!(D.trade && D.trade.allowed)) return "Choose a plan to use Share screen. Your plan also unlocks the bot.";
    return "";
  };
  window.SXSC.start = function () { var w = window.SXSC.why(); if (w) return w; if (WATCH) return "You are already sharing your screen."; start(); return ""; };
  window.SXSC.stop = function () { R = { kind: "idle" }; stop(); };
  window.SXSC.now = function () { if (WATCH && !BUSY) { clearTimeout(TIMER); readNow(); } };
  window.SXSC.native = function () { return NATIVE; };
  window.SXSC.state = function () { return { watching: WATCH, busy: BUSY, hidden: C.hidden, html: LH }; };
})();

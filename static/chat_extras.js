/* CH14: chat extras on the page. Three quick chips (Explain my last trade, My daily summary read aloud, Check my risk), a language switch (Auto / English / Swahili) and a Teach me switch.
   The page only chooses WORDS: it sends lang and mode with the normal chat message (chat_net.js reads window.sxChat.lang() and .mode()); the server (backend/chatextra.py) adds the rules and the facts.
   Nothing here calls the server itself and nothing is stored except two choices on this device (localStorage sx_chat_lang, sx_chat_teach), written inside try/catch.
   The daily summary chip is read aloud ONCE with the phone's own voice (window.sxVoice from CH11), unless hands-free is running or the voice already started by itself.
   The language also sets window.sxChat.voiceLang for the microphone (sw-KE or en-US; Auto leaves it empty so the browser decides). */
(function (root, factory) {
  var api = factory();
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (root && root.document && root.sxChat) api.mount(root);
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";
  var LANGS = ["auto", "en", "sw"], LK = "sx_chat_lang", TK = "sx_chat_teach";
  var NAME = { auto: "Auto", en: "English", sw: "Kiswahili" };
  var VOICE = { auto: "", en: "en-US", sw: "sw-KE" };
  var CHIPS = [
    { id: "explain", en: "Explain my last trade", sw: "Eleza biashara yangu ya mwisho", ask: { en: "Explain my last trade in simple words: why the bot took it and how it ended.", sw: "Nieleze biashara yangu ya mwisho kwa maneno rahisi: kwa nini bot iliichukua na iliishaje." } },
    { id: "daily", en: "My daily summary (read aloud)", sw: "Muhtasari wa leo (usomwe kwa sauti)", speak: true, ask: { en: "Give me my daily summary for the last 24 hours in 5 short sentences.", sw: "Nipe muhtasari wa saa 24 zilizopita kwa sentensi 5 fupi." } },
    { id: "risk", en: "Check my risk", sw: "Angalia hatari yangu", ask: { en: "Check my risk: is my risk per trade and my daily loss limit sensible for my balance?", sw: "Angalia hatari yangu: je, hatari kwa kila biashara na kikomo changu cha hasara cha kila siku vinafaa kwa salio langu?" } }
  ];
  function lang(v) { return LANGS.indexOf(v) >= 0 ? v : "auto"; }
  function next(v) { return LANGS[(LANGS.indexOf(lang(v)) + 1) % LANGS.length]; }
  function label(c, l) { return l === "sw" ? c.sw : c.en; }
  function ask(c, l) { return (l === "sw" ? c.ask.sw : c.ask.en); }

  /* controller: env = {send(text), busy(), voice() -> window.sxVoice or null, store: {get(k), set(k, v)}, onChange()} */
  function make(env) {
    var L = "auto", teach = false, pending = false;
    try { L = lang(env.store.get(LK)); teach = env.store.get(TK) === "1"; } catch (e) {}
    var me = {
      lang: function () { return L; },
      mode: function () { return teach ? "teach" : ""; },
      voiceLang: function () { return VOICE[L]; },
      setLang: function (v) { L = lang(v); try { env.store.set(LK, L); } catch (e) {} if (env.onChange) env.onChange(); },
      cycle: function () { me.setLang(next(L)); },
      setTeach: function (on) { teach = !!on; try { env.store.set(TK, teach ? "1" : "0"); } catch (e) {} if (env.onChange) env.onChange(); },
      chip: function (id) {
        var c = CHIPS.filter(function (x) { return x.id === id; })[0]; if (!c || env.busy()) return false;
        env.send(ask(c, L));
        if (!env.busy()) return false;                    /* the message did not go (nothing typed, still busy): no spoken reply later */
        pending = !!c.speak; return true;
      },
      done: function (ok, text) {                          /* chat.js: an answer is finished */
        if (!pending) return; pending = false;
        var v = env.voice && env.voice(); if (!ok || !v || typeof v.speak !== "function") return;
        if (typeof v.handsFree === "function" && v.handsFree() !== "off") return;          /* hands-free reads it already */
        if (typeof v.state === "function" && v.state() === "talking") return;               /* the voice already started by itself */
        v.speak(text);
      },
      cancel: function () { pending = false; }
    };
    return me;
  }

  function mount(w) {
    var doc = w.document, sx = w.sxChat, cx = doc.getElementById("cx"), chips = doc.getElementById("cxChips");
    if (!sx || !cx) return null;
    function el(tag, cls, text) { var e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
    var store = { get: function (k) { return w.localStorage.getItem(k); }, set: function (k, v) { w.localStorage.setItem(k, v); } };
    var CSS = [
      ".cx-ex{display:flex;align-items:center;gap:8px;margin:0 0 6px;flex-wrap:wrap}",
      ".cx-ex button{border:2px solid var(--line);background:var(--surface);color:var(--fg);border-radius:999px;padding:5px 12px;font:inherit;font-weight:800;font-size:13px}",
      ".cx-ex button[aria-pressed=true]{border-color:var(--green);background:var(--green-soft)}"
    ].join("\n");
    var sty = doc.createElement("style"); sty.id = "ch14"; sty.textContent = CSS; doc.head.appendChild(sty);
    var bar = el("div", "cx-ex"), lb = el("button"), tb = el("button", "", "Teach me"), btns = [];
    lb.type = "button"; tb.type = "button";
    var ctl = make({
      store: store, busy: function () { return !!(sx.busy && sx.busy()); }, send: function (t) { sx.send(t); }, voice: function () { return w.sxVoice || null; },
      onChange: function () { paint(); }
    });
    function paint() {
      var l = ctl.lang(); lb.textContent = "Language: " + NAME[l]; lb.setAttribute("aria-label", "Answer language: " + NAME[l] + ". Tap to change."); lb.title = lb.getAttribute("aria-label");
      tb.setAttribute("aria-pressed", ctl.mode() === "teach" ? "true" : "false"); tb.title = ctl.mode() === "teach" ? "Teach me mode is on" : "Turn on Teach me mode";
      btns.forEach(function (b) { b.el.textContent = label(b.c, l); });
      sx.voiceLang = ctl.voiceLang();
    }
    lb.addEventListener("click", function () { ctl.cycle(); });
    tb.addEventListener("click", function () { ctl.setTeach(ctl.mode() !== "teach"); });
    bar.appendChild(lb); bar.appendChild(tb);
    var cb = cx.querySelector && cx.querySelector(".cx-bar"); if (cb) cb.insertBefore(bar, cb.firstChild);
    CHIPS.forEach(function (c) {
      var b = el("button", "cx-chip", c.en); b.type = "button"; b.addEventListener("click", function () { ctl.chip(c.id); });
      if (chips) chips.appendChild(b); btns.push({ c: c, el: b });
    });
    var prevDone = sx.onDone; sx.onDone = function (ok, msg, text) { if (typeof prevDone === "function") prevDone(ok, msg, text); ctl.done(ok, text); };
    var prevReset = sx.onReset; sx.onReset = function () { if (typeof prevReset === "function") prevReset(); ctl.cancel(); };
    sx.lang = ctl.lang; sx.mode = ctl.mode; sx.extras = ctl;
    paint();
    return ctl;
  }

  return { make: make, mount: mount, LANGS: LANGS, CHIPS: CHIPS, next: next, lang: lang, VOICE: VOICE };
});

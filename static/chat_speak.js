/* CH11: spoken replies and hands-free. Free: the phone's own browser voice (speechSynthesis) reads answers aloud and CH9's browser speech recognition listens. Nothing here calls our server and there is no key.
   1) Spoken replies: a Listen / Stop button under every answer, and a speaker switch in the composer ("Read answers aloud", OFF until the person turns it on, remembered on this device only).
      Answers are read in short pieces (some browsers stop in the middle of a long piece); markdown signs, code and links are not read; at most 2000 characters; Swahili text picks a Swahili voice when the phone has one.
      The talking cartoon follows the speech: while it reads, window.sxChat.talkLevel() exists (CH10 looks it up each time); when the reading ends it is removed again.
   2) Hands-free: tap the headset switch -> the voice box listens (CH9) -> after about 2 seconds of silence your words are sent -> the answer is written and READ ALOUD -> the microphone opens again only AFTER the voice has stopped
      (so it never hears itself) -> repeat. It stops on: the headset switch, Cancel in the voice box, a typed message, New chat, leaving the Chat tab, hiding the page, nothing heard for 20 seconds, a failed answer, 12 turns, any microphone error.
      Hands-free can never confirm an action card: Confirm stays a tap.
   The controllers (makeVoice, makeHandsFree) have no page code in them, so node tests run them with fakes. Words from answers are never put in as HTML. */
(function () {
  "use strict";
  var MAXCHUNK = 180, SPEAK_MAX = 2000, KEY = "sx_chat_speak", SILENCE = 2200, IDLE_MS = 20000, RESUME = 600, MAXROUNDS = 12;
  var SW = ["na", "ya", "wa", "kwa", "ni", "hii", "hiyo", "sana", "habari", "asante", "tafadhali", "kuna", "siku", "biashara", "faida", "hasara", "weka", "nini", "vipi", "gani", "yangu", "wako", "wewe", "mimi", "sijui", "unaweza", "naomba", "kwamba", "lakini", "pia", "kama", "hapa", "leo", "kesho", "jana", "pesa", "ndiyo", "hapana", "sawa"];

  /* the words that will be read: no markdown signs, no code, no links */
  function clean(text) {
    var s = String(text == null ? "" : text);
    s = s.replace(/```[\s\S]*?```/g, " ").replace(/`([^`]*)`/g, "$1").replace(/https?:\/\/\S+/gi, " ");
    s = s.replace(/^\s{0,3}#{1,6}\s*/gm, "").replace(/^\s*[-*\u2022]\s+/gm, "").replace(/[*_~#>|]+/g, " ");
    return s.replace(/\s+/g, " ").trim();
  }
  /* short pieces: at sentence ends first, then commas, then spaces; no word is lost or cut */
  function chunk(text, max) {
    max = max || MAXCHUNK; var out = [], t = String(text || "").trim(); if (!t) return out;
    var parts = t.match(/[^.!?\n]+[.!?]*\s*/g) || [t];
    parts.forEach(function (p) {
      p = p.trim(); if (!p) return;
      while (p.length > max) {
        var cut = p.lastIndexOf(", ", max); if (cut < max * 0.4) cut = p.lastIndexOf(" ", max); if (cut < 1) cut = max;
        out.push(p.slice(0, cut + 1).trim()); p = p.slice(cut + 1).trim();
      }
      if (p) out.push(p);
    });
    return out.filter(Boolean);
  }
  function limit(text) { var s = String(text || ""); if (s.length <= SPEAK_MAX) return s; var c = s.lastIndexOf(" ", SPEAK_MAX); return s.slice(0, c > 0 ? c : SPEAK_MAX); }
  function lang(text) {          /* "sw" when the words are clearly Swahili, else "en" */
    var w = String(text || "").toLowerCase().match(/[a-z']+/g) || []; if (w.length < 3) return "en";
    var n = 0; w.forEach(function (x) { if (SW.indexOf(x) >= 0) n++; });
    return n >= 2 && n / w.length >= 0.12 ? "sw" : "en";
  }
  function pickVoice(voices, lg) {          /* the best voice for a language (a local one first), or null = the phone's default voice */
    var best = null; (voices || []).forEach(function (v) {
      if (!v || String(v.lang || "").toLowerCase().indexOf(lg) !== 0) return;
      if (!best || (v.localService && !best.localService)) best = v;
    });
    return best;
  }

  /* the player: one thing is read at a time; stop() and a newer speak() make every old piece harmless */
  function makeVoice(synth, Utter, now) {
    now = now || function () { return Date.now(); };
    var st = "idle", gen = 0, q = [], voice = null, ls = [], pulse = 0, api = { auto: false };
    function set(s) { if (st === s) return; st = s; ls.slice().forEach(function (f) { try { f(s); } catch (e) {} }); }
    function next(g) {
      if (g !== gen) return;
      if (!q.length) { set("idle"); return; }
      var u = new Utter(q.shift()); if (voice) { u.voice = voice; u.lang = voice.lang; } u.rate = 1;
      u.onboundary = function () { if (g === gen) pulse = now(); };
      u.onend = function () { next(g); };
      u.onerror = function () { if (g === gen) { q = []; set("idle"); } };
      try { synth.speak(u); } catch (e) { q = []; set("idle"); }
    }
    api.speak = function (text) {
      api.stop();
      var parts = chunk(limit(clean(text))); if (!parts.length) return false;
      var lg = lang(text); try { voice = pickVoice(synth.getVoices(), lg); } catch (e) { voice = null; }
      pulse = 0; gen++; q = parts; set("talking"); next(gen); return true;
    };
    api.stop = function () { gen++; q = []; try { synth.cancel(); } catch (e) {} set("idle"); };
    api.answer = function (text) { return api.auto ? api.speak(text) : false; };
    api.unlock = function () { try { var u = new Utter(" "); u.volume = 0; synth.speak(u); } catch (e) {} };          /* a tap lets the phone speak later without a tap */
    api.state = function () { return st; };
    api.listen = function (f) { if (typeof f === "function") ls.push(f); };
    api.level = function () {          /* 0..1 for the cartoon: a beat at each spoken word, else a gentle wave */
      if (st !== "talking") return 0;
      var age = now() - pulse; if (pulse && age < 600) return Math.min(1, 0.35 + 0.6 * Math.max(0, 1 - age / 220));
      return 0.4 + 0.2 * Math.sin(now() / 130);
    };
    return api;
  }

  /* the cartoon: while the voice talks, sx.talkLevel exists and the cartoon is "talking"; when it ends both go back */
  function bindCartoon(sx, voice) {
    voice.listen(function (s) {
      if (s === "talking") { sx.talkLevel = voice.level; if (sx.onPhase) sx.onPhase("talking"); }
      else { delete sx.talkLevel; if (sx.onPhase) sx.onPhase(typeof sx.phase === "function" ? sx.phase() : "idle"); }
    });
  }

  /* hands-free: listen -> send after silence -> wait for the answer -> read it -> listen again. The microphone is never open while the voice talks. */
  function makeHandsFree(env) {
    var S = {}, st = "off", round = 0, stopTick = null, cancelWait = null, startedAt = 0, lastWords = "", lastChange = 0, heard = false;
    function set(s) { st = s; if (env.onState) env.onState(s); }
    function clear() { if (stopTick) { stopTick(); stopTick = null; } if (cancelWait) { cancelWait(); cancelWait = null; } }
    function stop(why) {
      if (st === "off") return;
      var was = st; clear(); set("off");
      if (was === "listening" || was === "sending") { try { env.mic.cancel(); } catch (e) {} }
      try { env.speech.stop(); } catch (e) {}
      if (why && env.say) env.say(why);
    }
    function listen() {
      clear(); set("listening");
      var r = env.mic.start(); if (r && r.error) { stop(r.error); return; }
      startedAt = lastChange = env.now(); lastWords = ""; heard = false; stopTick = env.every(poll, 250);
    }
    function poll() {
      if (st !== "listening") return;
      if (env.mic.state() !== "listening") { stop("Hands-free stopped."); return; }          /* Cancel in the voice box, or the microphone stopped by itself */
      var w = env.mic.words(), now = env.now();
      if (w !== lastWords) { lastWords = w; lastChange = now; if (w) heard = true; }
      if (heard && w && now - lastChange >= SILENCE) { send(); return; }
      if (!heard && now - startedAt >= IDLE_MS) stop("I did not hear anything, so hands-free stopped.");
    }
    function send() {
      clear(); set("sending");
      var r = env.mic.send(); if (r && r.error) { stop(r.error); return; }
      round++; set("waiting");
    }
    function resume() { if (st !== "speaking") return; cancelWait = env.after(function () { cancelWait = null; if (st === "speaking") listen(); }, RESUME); }
    S.start = function () {
      if (st !== "off") return { error: "Already on." };
      if (!env.supported()) return { error: "Hands-free needs voice typing, which is not available here." };
      if (env.chat.busy()) return { error: "Wait for the answer to finish first." };
      round = 0; listen(); return st === "off" ? { error: "Hands-free could not start." } : { ok: true };
    };
    S.stop = stop;
    S.state = function () { return st; };
    S.round = function () { return round; };
    S.noteSend = function () { if (st !== "off" && st !== "sending") stop("Hands-free stopped."); };          /* a message typed by the person */
    S.done = function (ok, text) {          /* chat.js says an answer is finished */
      if (st !== "waiting") return;
      if (!ok) { stop("That answer did not arrive, so hands-free stopped."); return; }
      if (round >= MAXROUNDS) { stop("Hands-free stopped after " + MAXROUNDS + " turns. Tap it to start again."); return; }
      set("speaking");
      if (!env.speech.speak(text)) resume();
    };
    S.speechState = function (s) { if (s === "idle" && st === "speaking") resume(); };
    return S;
  }

  var API = { clean: clean, chunk: chunk, limit: limit, lang: lang, pickVoice: pickVoice, makeVoice: makeVoice, makeHandsFree: makeHandsFree, bindCartoon: bindCartoon, SPEAK_MAX: SPEAK_MAX, MAXCHUNK: MAXCHUNK, SILENCE: SILENCE, IDLE_MS: IDLE_MS, RESUME: RESUME, MAXROUNDS: MAXROUNDS };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window === "undefined" || typeof document === "undefined" || !window.sxChat || !window.speechSynthesis || !window.SpeechSynthesisUtterance) return;

  /* ---------------- the page ---------------- */
  var sx = window.sxChat, tools = sx.tools, vw = document.getElementById("view-chat"), cx = document.getElementById("cx");
  var CSS = [
    ".cx-spk{flex:none;width:36px;height:36px;border-radius:50%;border:2px solid var(--line);background:var(--surface2);color:var(--muted);display:grid;place-items:center;padding:0}",
    ".cx-spk[aria-pressed=true]{border-color:var(--green);background:var(--green-soft);color:var(--fg)}",
    ".cx-spk svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}",
    ".cx-listen{display:block;width:fit-content;margin-top:8px;border:2px solid var(--line);background:var(--surface);color:var(--fg);border-radius:999px;padding:4px 12px;font:inherit;font-size:13px;font-weight:800}",
    ".cx-hf{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:0 0 6px;padding:8px 12px;border:2px solid var(--green);border-radius:999px;background:var(--green-soft);font-weight:800}",
    ".cx-hf[hidden]{display:none}",
    ".cx-hf button{flex:none;border:0;font:inherit;font-weight:800;padding:6px 14px;border-radius:999px;background:var(--surface);color:var(--fg)}"
  ].join("\n");
  var sty = document.createElement("style"); sty.textContent = CSS; document.head.appendChild(sty);

  var voice = makeVoice(window.speechSynthesis, window.SpeechSynthesisUtterance), active = null, btns = [];
  try { voice.auto = window.localStorage.getItem(KEY) === "1"; } catch (e) { voice.auto = false; }          /* OFF unless the person turned it on */
  var hf = null;
  voice.listen(function (s) {
    btns.forEach(function (b) { b.textContent = (s === "talking" && b === active) ? "Stop" : "Listen"; });
    if (hf) hf.speechState(s);
    try { window.dispatchEvent(new CustomEvent("sxvoice", { detail: { state: s } })); } catch (e) {}
  });
  bindCartoon(sx, voice);

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
  function icon(paths) {
    var NS = "http://www.w3.org/2000/svg", sv = document.createElementNS(NS, "svg"); sv.setAttribute("viewBox", "0 0 24 24"); sv.setAttribute("aria-hidden", "true");
    paths.forEach(function (d) { var p = document.createElementNS(NS, "path"); p.setAttribute("d", d); sv.appendChild(p); }); return sv;
  }
  var tg = el("button", "cx-spk"); tg.type = "button"; tg.appendChild(icon(["M4 9v6h4l5 4V5L8 9H4z", "M16.5 8.5a5 5 0 0 1 0 7"]));
  function paint() { var w = voice.auto ? "Read answers aloud: on" : "Read answers aloud: off"; tg.setAttribute("aria-pressed", voice.auto ? "true" : "false"); tg.setAttribute("aria-label", w); tg.title = w; }
  tg.addEventListener("click", function () {
    voice.auto = !voice.auto; try { window.localStorage.setItem(KEY, voice.auto ? "1" : "0"); } catch (e) {}
    if (voice.auto) voice.unlock(); else voice.stop();
    paint();
  });
  paint(); if (tools) tools.appendChild(tg);
  if (vw) vw.addEventListener("pointerdown", function () { voice.unlock(); }, { once: true, capture: true });          /* the first tap in the chat prepares the voice */

  /* hands-free: only where CH9's voice typing exists */
  var bar = el("div", "cx-hf"), barTxt = el("span", "", ""), barStop = el("button", "", "Stop"); barStop.type = "button"; bar.hidden = true; bar.appendChild(barTxt); bar.appendChild(barStop);
  var hb = el("button", "cx-spk"); hb.type = "button"; hb.appendChild(icon(["M4 14v-2a8 8 0 0 1 16 0v2", "M4 14h3v5H4zM17 14h3v5h-3z"]));
  function hfPaint(s) {
    var on = s !== "off"; hb.setAttribute("aria-pressed", on ? "true" : "false"); var w = on ? "Hands-free: on. Tap to stop." : "Hands-free: off"; hb.setAttribute("aria-label", w); hb.title = w;
    bar.hidden = !on; barTxt.textContent = s === "listening" ? "Hands-free: listening" : s === "sending" ? "Hands-free: sending" : s === "waiting" ? "Hands-free: thinking" : s === "speaking" ? "Hands-free: speaking" : "";
  }
  var hintTm = null, hint = document.getElementById("cxHint");
  function say(t) { if (!hint || !t) return; hint.textContent = t; clearTimeout(hintTm); hintTm = setTimeout(function () { hint.textContent = ""; }, 8000); }
  if (typeof sx.voiceStart === "function" && sx.voiceSupported && sx.voiceSupported()) {
    hf = makeHandsFree({
      supported: function () { return !!(sx.voiceSupported && sx.voiceSupported()); }, chat: { busy: function () { return sx.busy ? sx.busy() : false; } },
      mic: { start: function () { return sx.voiceStart(); }, send: function () { return sx.voiceSend(); }, cancel: function () { sx.voiceCancel(); }, state: function () { return sx.voiceState(); }, words: function () { return sx.voiceWords(); } },
      speech: { speak: function (t) { active = null; return voice.speak(t); }, stop: function () { voice.stop(); } },
      now: function () { return Date.now(); }, every: function (fn, ms) { var h = setInterval(fn, ms); return function () { clearInterval(h); }; },
      after: function (fn, ms) { var h = setTimeout(fn, ms); return function () { clearTimeout(h); }; }, say: say, onState: hfPaint
    });
    hb.addEventListener("click", function () { if (hf.state() !== "off") { hf.stop("Hands-free stopped."); return; } voice.unlock(); var r = hf.start(); if (r.error) say(r.error); });
    barStop.addEventListener("click", function () { hf.stop("Hands-free stopped."); });
    hfPaint("off"); if (tools) tools.appendChild(hb);
    var cb = cx && cx.querySelector(".cx-bar"); if (cb) cb.insertBefore(bar, cb.firstChild);          /* inside the composer bar, so it moves with it */
  }

  function addListen(msg, text) {
    var t = msg && msg.querySelector && msg.querySelector(".cx-t"); if (!t || !clean(text)) return;
    var b = el("button", "cx-listen", "Listen"); b.type = "button"; btns.push(b);
    b.addEventListener("click", function () { if (voice.state() === "talking" && active === b) { voice.stop(); return; } active = b; voice.speak(text); });
    t.appendChild(b);
  }
  sx.onDone = function (ok, msg, text) {          /* chat.js: an answer is finished (ok = it arrived, msg = its bubble) */
    if (ok) addListen(msg, text);
    if (hf && hf.state() !== "off") { hf.done(ok, text); return; }
    if (ok && voice.auto) { active = null; voice.speak(text); }
  };
  sx.onSend = function () { if (hf) hf.noteSend(); voice.stop(); };          /* a new message stops the voice (and hands-free, unless hands-free sent it) */
  var prev = sx.onReset; sx.onReset = function () { if (typeof prev === "function") prev(); if (hf) hf.stop(""); voice.stop(); btns = []; };
  window.addEventListener("hashchange", function () { if (location.hash !== "#chat") { if (hf) hf.stop("Hands-free stopped."); voice.stop(); } });
  window.addEventListener("pagehide", function () { if (hf) hf.stop(""); voice.stop(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden) { if (hf) hf.stop("Hands-free stopped."); voice.stop(); } });

  window.sxVoice = { speak: function (t) { return voice.speak(t); }, stop: voice.stop, state: voice.state, listen: voice.listen, auto: function (on) { if (on === undefined) return voice.auto; voice.auto = !!on; paint(); return voice.auto; }, handsFree: function () { return hf ? hf.state() : "off"; } };
})();

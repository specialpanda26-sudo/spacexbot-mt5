/* CH11 (part 1): voice replies. The chat can read an answer aloud with the phone's own browser voice (speechSynthesis): free, nothing is sent anywhere, no key.
   Two ways: a Listen button under each answer, and a switch in the composer ("Read answers aloud", OFF until the person turns it on; remembered on this device only).
   Long answers are read in short pieces (some browsers stop in the middle of one long piece); markdown signs, code and links are not read out; Swahili text picks a Swahili voice when the phone has one.
   Any new message, New chat, leaving the Chat tab or hiding the page stops the voice. Hands-free (listen, send, speak, listen again) is part 2 and needs the microphone from CH9.
   window.sxVoice = { speak(text), stop(), state(), listen(fn), auto(bool) } is the plug-in point for CH10 (the talking cartoon) and CH11 part 2. */
(function () {
  "use strict";
  var MAXCHUNK = 180, SPEAK_MAX = 2000, KEY = "sx_chat_speak";
  var SW = ["na", "ya", "wa", "kwa", "ni", "hii", "hiyo", "sana", "habari", "asante", "tafadhali", "kuna", "siku", "biashara", "faida", "hasara", "weka", "nini", "vipi", "gani", "yangu", "wako", "wewe", "mimi", "sijui", "unaweza", "naomba", "kwamba", "lakini", "pia", "kama", "hapa", "leo", "kesho", "jana", "pesa", "ndiyo", "hapana", "sawa"];

  /* the words that will be read: no markdown signs, no code, no links */
  function clean(text) {
    var s = String(text == null ? "" : text);
    s = s.replace(/```[\s\S]*?```/g, " ").replace(/`([^`]*)`/g, "$1").replace(/https?:\/\/\S+/gi, " ");
    s = s.replace(/^\s{0,3}#{1,6}\s*/gm, "").replace(/^\s*[-*\u2022]\s+/gm, "").replace(/[*_~#>|]+/g, " ");
    return s.replace(/\s+/g, " ").trim();
  }
  /* short pieces for the voice: at sentence ends first, then at commas, then at spaces; no word is lost or cut */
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
  /* "sw" when the words are clearly Swahili, else "en" */
  function lang(text) {
    var w = String(text || "").toLowerCase().match(/[a-z']+/g) || []; if (w.length < 3) return "en";
    var n = 0; w.forEach(function (x) { if (SW.indexOf(x) >= 0) n++; });
    return n >= 2 && n / w.length >= 0.12 ? "sw" : "en";
  }
  /* the best voice for a language, or null (then the phone's default voice is used) */
  function pickVoice(voices, lg) {
    var best = null; (voices || []).forEach(function (v) {
      if (!v || String(v.lang || "").toLowerCase().indexOf(lg) !== 0) return;
      if (!best || (v.localService && !best.localService)) best = v;
    });
    return best;
  }

  /* the player: one thing is read at a time; stop() and a newer speak() make every old piece harmless */
  function makeVoice(synth, Utter) {
    var st = "idle", gen = 0, q = [], voice = null, ls = [], api = { auto: false };
    function set(s) { if (st === s) return; st = s; ls.slice().forEach(function (f) { try { f(s); } catch (e) {} }); }
    function next(g) {
      if (g !== gen) return;
      if (!q.length) { set("idle"); return; }
      var u = new Utter(q.shift()); if (voice) { u.voice = voice; u.lang = voice.lang; } u.rate = 1;
      u.onend = function () { next(g); };
      u.onerror = function () { if (g === gen) { q = []; set("idle"); } };
      try { synth.speak(u); } catch (e) { q = []; set("idle"); }
    }
    api.speak = function (text) {
      api.stop();
      var parts = chunk(limit(clean(text))); if (!parts.length) return false;
      var lg = lang(text); try { voice = pickVoice(synth.getVoices(), lg); } catch (e) { voice = null; }
      gen++; q = parts; set("talking"); next(gen); return true;
    };
    api.stop = function () { gen++; q = []; try { synth.cancel(); } catch (e) {} set("idle"); };
    api.answer = function (text) { if (api.auto) return api.speak(text); return false; };
    api.unlock = function () { try { var u = new Utter(" "); u.volume = 0; synth.speak(u); } catch (e) {} };          /* a tap lets the phone speak later without a tap */
    api.state = function () { return st; };
    api.listen = function (f) { if (typeof f === "function") ls.push(f); };
    return api;
  }

  var API = { clean: clean, chunk: chunk, limit: limit, lang: lang, pickVoice: pickVoice, makeVoice: makeVoice, SPEAK_MAX: SPEAK_MAX, MAXCHUNK: MAXCHUNK };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window === "undefined" || !window.sxChat || !window.speechSynthesis || !window.SpeechSynthesisUtterance) return;

  var CSS = [
    ".cx-spk{flex:none;width:36px;height:36px;border-radius:50%;border:2px solid var(--line);background:var(--surface2);color:var(--muted);display:grid;place-items:center;padding:0}",
    ".cx-spk[aria-pressed=true]{border-color:var(--green);background:var(--green-soft);color:var(--fg)}",
    ".cx-spk svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}",
    ".cx-listen{display:block;width:fit-content;margin-top:8px;border:2px solid var(--line);background:var(--surface);color:var(--fg);border-radius:999px;padding:4px 12px;font:inherit;font-size:13px;font-weight:800}"
  ].join("\n");
  var S = document.createElement("style"); S.textContent = CSS; document.head.appendChild(S);

  var voice = makeVoice(window.speechSynthesis, window.SpeechSynthesisUtterance), active = null, btns = [];
  try { voice.auto = window.localStorage.getItem(KEY) === "1"; } catch (e) { voice.auto = false; }          /* OFF unless the person turned it on */
  voice.listen(function (s) { btns.forEach(function (b) { b.textContent = (s === "talking" && b === active) ? "Stop" : "Listen"; }); try { window.dispatchEvent(new CustomEvent("sxvoice", { detail: { state: s } })); } catch (e) {} });

  var tg = document.createElement("button"); tg.type = "button"; tg.className = "cx-spk";
  var NS = "http://www.w3.org/2000/svg", sv = document.createElementNS(NS, "svg"); sv.setAttribute("viewBox", "0 0 24 24"); sv.setAttribute("aria-hidden", "true");
  ["M4 9v6h4l5 4V5L8 9H4z", "M16.5 8.5a5 5 0 0 1 0 7"].forEach(function (d) { var pa = document.createElementNS(NS, "path"); pa.setAttribute("d", d); sv.appendChild(pa); }); tg.appendChild(sv);
  function paint() { var w = voice.auto ? "Read answers aloud: on" : "Read answers aloud: off"; tg.setAttribute("aria-pressed", voice.auto ? "true" : "false"); tg.setAttribute("aria-label", w); tg.title = w; }
  tg.addEventListener("click", function () {
    voice.auto = !voice.auto; try { window.localStorage.setItem(KEY, voice.auto ? "1" : "0"); } catch (e) {}
    if (voice.auto) voice.unlock(); else voice.stop();
    paint();
  });
  paint();
  var tools = window.sxChat.tools; if (tools) tools.appendChild(tg);

  var vw = document.getElementById("view-chat");
  if (vw) vw.addEventListener("pointerdown", function () { voice.unlock(); }, { once: true, capture: true });          /* the first tap in the chat prepares the voice */

  function addListen(msg, text) {
    var t = msg && msg.querySelector && msg.querySelector(".cx-t"); if (!t || !clean(text)) return;
    var b = document.createElement("button"); b.type = "button"; b.className = "cx-listen"; b.textContent = "Listen"; btns.push(b);
    b.addEventListener("click", function () { if (voice.state() === "talking" && active === b) { voice.stop(); return; } active = b; voice.speak(text); });
    t.appendChild(b);
  }
  window.sxChat.onAnswer = function (msg, text) { addListen(msg, text); if (voice.auto) { active = null; voice.speak(text); } };          /* chat.js calls this when an answer is complete */
  window.sxChat.onSend = function () { voice.stop(); };
  var prev = window.sxChat.onReset; window.sxChat.onReset = function () { if (typeof prev === "function") prev(); voice.stop(); btns = []; };
  window.addEventListener("hashchange", function () { if (location.hash !== "#chat") voice.stop(); });
  window.addEventListener("pagehide", function () { voice.stop(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden) voice.stop(); });

  window.sxVoice = { speak: function (t) { return voice.speak(t); }, stop: voice.stop, state: voice.state, listen: voice.listen, auto: function (on) { if (on === undefined) return voice.auto; voice.auto = !!on; paint(); return voice.auto; } };
})();

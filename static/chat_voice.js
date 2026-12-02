/* CH9: voice input for the chat. A microphone button next to Send opens a voice box: beeping bars in the centre, your words as you speak,
   a timer, a small live waveform, Cancel and Send. Free: it uses the browser's own speech recognition (no server, no key, no cost).
   The words are only typed into the message box and sent like typed words: nothing here calls our server. The browser's speech service may process the sound
   (the box says so). The microphone is released the moment you tap Cancel or Send, or when it stops.
   The controller (make) has no page code in it, so node tests can run it with fakes. Words are written with textContent, never as HTML.
   CH10 will move the cartoon with window.sxChat.voiceLevel(); CH11 adds spoken replies; CH15 adds the Android microphone permission. */
(function () {
  "use strict";
  var WAIT = "Wait for the answer to finish first.";
  var NOSUP = "Voice typing is not available here. Use the microphone on your keyboard instead.";
  var NOHEAR = "I did not hear anything. Try again.";

  function join(a, b) { a = String(a || "").trim(); return (a ? a + " " : "") + b; }

  function make(env) {
    var MAXSEC = env.maxSec || 120, MAXRESTART = env.android ? 90 : 30;          /* a phone starts a new session after every phrase */
    var S = {}, st = "idle", rec = null, base = "", cur = "", secs = 0, t0 = 0, stopTick = null, restarts = 0, usedMeter = false, retried = false, last = 0, gen = 0, cb = function () {};
    function collect(results) {          /* ALL results of this session, rebuilt every time (never added up); a final that the next final repeats and extends is dropped */
      var fin = [], inter = "";
      for (var k = 0; k < results.length; k++) { var x = results[k], t = String((x[0] && x[0].transcript) || "").trim(); if (!t) continue; if (x.isFinal) fin.push(t); else inter += (inter ? " " : "") + t; }
      var keep = fin.filter(function (t, n) { var nx = fin[n + 1]; return !(nx && nx.length > t.length && nx.toLowerCase().indexOf(t.toLowerCase()) === 0); });
      return (keep.join(" ") + (inter ? (keep.length ? " " : "") + inter : "")).trim();
    }
    function words() { return (base + " " + cur).replace(/\s+/g, " ").trim(); }
    function emit(x) { x = x || {}; cb({ state: st, secs: secs, words: words(), error: x.error || "", note: x.note || "" }); }
    function detach(r) { if (r) { r.onresult = r.onerror = r.onend = r.onspeechstart = null; } }
    function stopAll() {
      gen++;
      if (stopTick) { stopTick(); stopTick = null; }
      var r = rec; rec = null; detach(r); if (r) { try { r.abort(); } catch (e) {} }
      if (env.meter) { try { env.meter.stop(); } catch (e) {} }
      usedMeter = false;
    }
    function toBox(w, note, err) { st = "idle"; if (w) env.chat.setInput(join(env.chat.getInput(), w)); emit({ note: note, error: err }); }
    function fail(msg) { var w = words(); stopAll(); toBox(w, w ? "Your words are in the box." : "", msg); }
    function timeUp() { var w = words(); stopAll(); toBox(w, w ? "Time limit reached. Your words are in the box. Check them and tap Send." : "", w ? "" : NOHEAR); }
    function tick() { secs = Math.floor((env.now() - t0) / 1000); if (secs >= MAXSEC) { timeUp(); return; } emit(); }

    function begin() {
      var g = gen, r;
      try { r = new env.Rec(); } catch (e) { fail("Voice typing could not start. Try again."); return; }
      rec = r; r.lang = env.lang(); r.continuous = !env.android;          /* Android Chrome repeats words in continuous mode: there one session = one phrase, and onend starts the next */ r.interimResults = true; r.maxAlternatives = 1;
      r.onspeechstart = function () { if (g === gen) last = env.now(); };
      r.onresult = function (e) {
        if (g !== gen || st !== "listening") return;
        cur = collect(e.results); last = env.now(); emit();
      };
      r.onerror = function (e) {
        if (g !== gen || st !== "listening") return;
        var c = e && e.error;
        if (c === "aborted" || c === "no-speech") return;                    /* nothing wrong: onend restarts the listening */
        if (c === "audio-capture" && usedMeter && !retried) {                /* the picture meter and the recogniser can fight over the microphone on some phones: go on without the meter */
          retried = true; try { env.meter.stop(); } catch (x) {} usedMeter = false; detach(r); rec = null; begin(); return;
        }
        if (c === "not-allowed" || c === "service-not-allowed") return fail(env.app ? "The microphone is blocked. Open your phone Settings > Apps > spaceXBot > Permissions, allow Microphone, then try again." : "The microphone is blocked. Allow it for this site in your browser or phone settings, then try again.");
        if (c === "network") return fail("Voice typing needs an internet connection.");
        if (c === "audio-capture") return fail("No microphone was found.");
        fail("Voice typing stopped. Try again.");
      };
      r.onend = function () {                                                /* browsers end a listening session by themselves after a while: keep going, keep the words */
        if (g !== gen || st !== "listening") return;
        base = words(); cur = ""; rec = null;
        if (++restarts > MAXRESTART) return timeUp();
        begin();
      };
      try { r.start(); } catch (e) { fail("Voice typing could not start. Try again."); }
    }

    S.supported = function () { return !!env.Rec; };
    S.on = function (fn) { cb = fn || function () {}; };
    S.state = function () { return st; };
    S.words = words;
    S.start = function () {
      if (!env.Rec) return { error: NOSUP };
      if (st !== "idle") return { error: "Already listening." };
      if (env.chat.busy()) return { error: WAIT };
      st = "listening"; base = cur = ""; secs = 0; restarts = 0; retried = false; last = 0; t0 = env.now();
      var g = ++gen; stopTick = env.every(tick, 250);
      var m; try { m = env.meter ? env.meter.start() : false; } catch (e) { m = false; }
      Promise.resolve(m).then(function (ok) { if (g !== gen || st !== "listening") return; usedMeter = !!ok; begin(); },
                              function () { if (g !== gen || st !== "listening") return; usedMeter = false; begin(); });
      emit(); return { ok: true };
    };
    S.cancel = function () { if (st !== "listening") return; stopAll(); st = "idle"; base = cur = ""; emit(); };
    S.send = function () {
      if (st !== "listening") return { error: "Not listening." };
      var w = words(); stopAll(); st = "idle";
      if (!w) { emit({ error: NOHEAR }); return { error: NOHEAR }; }
      if (env.chat.busy()) { env.chat.setInput(join(env.chat.getInput(), w)); emit({ note: "Your words are in the box." }); return { error: WAIT }; }
      var text = join(env.chat.getInput(), w); env.chat.setInput(text); env.chat.send(); emit();
      return { ok: true, text: text };
    };
    S.level = function () {
      if (st !== "listening") return 0;
      if (usedMeter) { try { return env.meter.level(); } catch (e) { return 0; } }
      var age = env.now() - last; return last && age < 500 ? 0.65 * (1 - age / 500) : 0.05;          /* no meter: the bars follow when speech is heard */
    };
    return S;
  }

  var API = { make: make, join: join };          /* node tests use make() with fakes */
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window === "undefined" || typeof document === "undefined" || !window.sxChat) return;

  /* ---------------- the page ---------------- */
  var AC = window.AudioContext || window.webkitAudioContext;
  function makeMeter() {
    var ctx = null, an = null, stream = null, buf = null, lvl = 0, token = 0;
    function release() { if (stream) { stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} }); stream = null; } if (ctx) { try { ctx.close(); } catch (e) {} ctx = null; } an = null; lvl = 0; }
    return {
      start: function () {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !AC) return Promise.resolve(false);
        var my = ++token;
        return navigator.mediaDevices.getUserMedia({ audio: true }).then(function (s) {
          if (my !== token) { s.getTracks().forEach(function (t) { t.stop(); }); return false; }          /* cancelled while the permission box was open */
          stream = s; try { ctx = new AC(); an = ctx.createAnalyser(); an.fftSize = 512; ctx.createMediaStreamSource(s).connect(an); buf = new Uint8Array(an.fftSize); } catch (e) { release(); return false; }
          return true;
        }, function () { return false; });
      },
      level: function () {
        if (!an) return 0; an.getByteTimeDomainData(buf); var sum = 0;
        for (var i = 0; i < buf.length; i++) { var v = (buf[i] - 128) / 128; sum += v * v; }
        lvl = Math.max(Math.min(1, Math.sqrt(sum / buf.length) * 4), lvl * 0.85); return lvl;
      },
      stop: function () { token++; release(); }
    };
  }
  var Rec = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  var sx = window.sxChat, input = document.getElementById("cxIn"), sendBtn = document.getElementById("cxSend"), hint = document.getElementById("cxHint"), cx = document.getElementById("cx");
  if (!input || !sendBtn || !cx) return;
  var ctl = make({
    Rec: Rec, android: /Android/i.test(navigator.userAgent || ""), app: !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform()), meter: makeMeter(), now: function () { return Date.now(); },
    every: function (fn, ms) { var h = setInterval(fn, ms); return function () { clearInterval(h); }; },
    lang: function () { return (sx && sx.voiceLang) || document.documentElement.lang || navigator.language || "en-US"; },          /* CH14 sets sxChat.voiceLang (sw-KE or en-US); empty = the page or phone language */
    chat: {
      busy: function () { return sx.busy ? sx.busy() : false; }, getInput: function () { return input.value; },
      setInput: function (t) { input.value = t; input.dispatchEvent(new Event("input", { bubbles: true })); }, send: function () { sx.send(); }
    }
  });
  sx.voiceLevel = ctl.level; sx.voiceState = ctl.state;
  sx.voiceWords = ctl.words; sx.voiceCancel = ctl.cancel; sx.voiceSupported = ctl.supported;          /* CH11: hands-free drives this same voice box */
  sx.voiceSend = function () { var r = ctl.send(); if (r && r.error) say(r.error); return r; };
  sx.voiceStart = function () { var r = ctl.start(); if (r.error) say(r.error); else show(true); return r; };

  var CSS = [
    ".cx-mic{flex:none;width:42px;height:42px;border-radius:50%;border:2px solid var(--line);background:var(--surface);color:var(--fg);display:grid;place-items:center;margin-right:6px}",
    ".cx-mic:active{background:var(--surface2)}",
    ".cx-mic svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}",
    ".cx-vo{position:fixed;inset:0;z-index:60;display:flex;flex-direction:column;justify-content:space-between;background:var(--bg);padding:env(safe-area-inset-top,0) 16px env(safe-area-inset-bottom,0)}",
    ".cx-vo[hidden]{display:none}",
    ".cx-vmid{flex:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;min-height:0;text-align:center}",
    ".cx-vbars{display:flex;align-items:center;justify-content:center;gap:9px;height:110px}",
    ".cx-vbars i{display:block;width:14px;height:12px;border-radius:8px;background:var(--green);transition:height .08s linear}",
    ".cx-vwords{margin:0;max-width:560px;max-height:34vh;overflow:auto;font-size:20px;font-weight:800;line-height:1.35;color:var(--fg);overflow-wrap:anywhere}",
    ".cx-vwords.cx-wait{color:var(--muted)}",
    ".cx-vnote{margin:0;max-width:420px;font-size:12px;font-weight:700;color:var(--muted)}",
    ".cx-vbox{display:flex;align-items:center;gap:10px;margin:0 auto 14px;width:100%;max-width:560px;padding:10px;border:2px solid var(--line);border-radius:999px;background:var(--surface)}",
    ".cx-vbox button{flex:none;border:0;font:inherit;font-weight:800;padding:11px 16px;border-radius:999px}",
    ".cx-vcancel{background:var(--surface2);color:var(--fg)}",
    ".cx-vsend{background:var(--green);color:var(--on-green)}",
    ".cx-vwave{flex:1;display:flex;align-items:center;justify-content:center;gap:3px;height:34px;min-width:0;overflow:hidden}",
    ".cx-vwave i{display:block;width:4px;height:4px;border-radius:3px;background:var(--muted)}",
    ".cx-vtime{flex:none;min-width:38px;text-align:center;font-weight:800;font-variant-numeric:tabular-nums;color:var(--fg)}"
  ].join("\n");
  var sty = document.createElement("style"); sty.textContent = CSS; document.head.appendChild(sty);

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
  var mic = el("button", "cx-mic"); mic.type = "button"; mic.setAttribute("aria-label", "Voice typing");
  (function () {                                                          /* a fixed icon drawn with the DOM, no HTML strings */
    var NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), r = document.createElementNS(NS, "rect"), p = document.createElementNS(NS, "path");
    svg.setAttribute("viewBox", "0 0 24 24"); r.setAttribute("x", "9"); r.setAttribute("y", "3"); r.setAttribute("width", "6"); r.setAttribute("height", "11"); r.setAttribute("rx", "3");
    p.setAttribute("d", "M5 11a7 7 0 0 0 14 0M12 18v3"); svg.appendChild(r); svg.appendChild(p); mic.appendChild(svg);
  })();
  sendBtn.parentNode.insertBefore(mic, sendBtn);

  var ov = el("div", "cx-vo"), mid = el("div", "cx-vmid"), bars = el("div", "cx-vbars"), wordsEl = el("p", "cx-vwords cx-wait", "Listening..."), note = el("p", "cx-vnote", "Voice typing uses your browser's speech service. Your words go into the message box when you tap Send.");
  var box = el("div", "cx-vbox"), bCancel = el("button", "cx-vcancel", "Cancel"), wave = el("div", "cx-vwave"), timeEl = el("span", "cx-vtime", "0:00"), bSend = el("button", "cx-vsend", "Send");
  ov.hidden = true; ov.setAttribute("role", "dialog"); ov.setAttribute("aria-modal", "true"); ov.setAttribute("aria-label", "Voice typing"); wordsEl.setAttribute("aria-live", "polite");
  bCancel.type = bSend.type = "button"; bCancel.setAttribute("aria-label", "Cancel voice typing"); bSend.setAttribute("aria-label", "Send what you said");
  var B = [], W = [], i;
  for (i = 0; i < 7; i++) { var b = document.createElement("i"); bars.appendChild(b); B.push(b); }
  for (i = 0; i < 28; i++) { var w = document.createElement("i"); wave.appendChild(w); W.push(w); }
  mid.appendChild(bars); mid.appendChild(wordsEl); mid.appendChild(note);
  box.appendChild(bCancel); box.appendChild(wave); box.appendChild(timeEl); box.appendChild(bSend);
  ov.appendChild(mid); ov.appendChild(box); document.body.appendChild(ov);

  var raf = 0, hist = [], still = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  function frame() {
    var l = ctl.level(); hist.push(l); if (hist.length > W.length) hist.shift();
    for (var k = 0; k < B.length; k++) { var m = still ? 0.3 : Math.max(0.08, Math.min(1, l * (0.55 + 0.45 * Math.abs(Math.sin(Date.now() / 140 + k * 0.9))))); B[k].style.height = Math.round(12 + m * 98) + "px"; }
    for (var j = 0; j < W.length; j++) { var h = hist[hist.length - W.length + j]; W[j].style.height = Math.round(4 + (h || 0) * 30) + "px"; }
    raf = requestAnimationFrame(frame);
  }
  function clock(s) { return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + (s % 60); }
  var hintTm = null;
  function say(t) { if (!hint || !t) return; hint.textContent = t; clearTimeout(hintTm); hintTm = setTimeout(function () { hint.textContent = ""; }, 6000); }
  function show(on) {
    if (on) { ov.hidden = false; hist = []; cancelAnimationFrame(raf); frame(); bSend.focus(); }
    else { ov.hidden = true; cancelAnimationFrame(raf); mic.focus(); }
  }
  ctl.on(function (s) {
    if (sx.onVoice) sx.onVoice(s.state);          /* CH10: the cartoon listens too */
    if (s.state === "listening") { timeEl.textContent = clock(s.secs); wordsEl.textContent = s.words || "Listening..."; wordsEl.className = "cx-vwords" + (s.words ? "" : " cx-wait"); wordsEl.scrollTop = wordsEl.scrollHeight; }
    else { if (!ov.hidden) show(false); say(s.error || s.note); }
  });
  mic.addEventListener("click", function () { var r = ctl.start(); if (r.error) say(r.error); else show(true); });
  bCancel.addEventListener("click", function () { ctl.cancel(); });
  bSend.addEventListener("click", function () { var r = ctl.send(); if (r && r.error) say(r.error); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !ov.hidden) ctl.cancel(); });
  document.addEventListener("visibilitychange", function () { if (document.hidden && ctl.state() === "listening") ctl.cancel(); });          /* the app goes to the background: the microphone is let go */
  window.addEventListener("hashchange", function () { if (location.hash !== "#chat" && ctl.state() === "listening") ctl.cancel(); });          /* the phone's Back button or another tab: the microphone is let go */
  window.addEventListener("pagehide", function () { if (ctl.state() === "listening") ctl.cancel(); });
})();

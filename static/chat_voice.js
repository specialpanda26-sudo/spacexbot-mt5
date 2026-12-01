/* CH9: voice input for the Chat tab (Section 9).
   A mic button sits beside Send. Tap it and the composer box turns into a RECORDING BOX (Cancel, live waveform, timer, Send) and a voice card opens in the CENTRE of the
   screen: bars that beat with your voice, the words appearing as the browser turns speech into text, and a status that says Listening or Transcribing.
   Send puts the words in the box and sends them like typed words; Cancel throws them away. Nothing is recorded or kept by spaceXBot: the words are made by the BROWSER'S
   own speech service (free version, owner's decision) and only the finished text is sent, through the normal chat.
   Plugs into the shell (static/chat.js): window.sxChat.send(), window.sxChat.busy(). Adds window.sxChat.voice = { start, send, cancel, active }.
   The pure part (fmtTime, rms, spectrumBars, cleanText, joinTyped, makeTranscript, errorWords, nextAfterEnd, supportOf, label) also loads in node, for tests/test_ch9.py. */
(function (root) {
  "use strict";
  var LIM = { maxSec: 180, maxChars: 4000, restartMax: 60, quickMs: 700, quickEnds: 3, stopWaitMs: 900, bars: 15, wave: 28 };
  var SAY = {
    none: "I did not hear anything. Try again.",
    blocked: "The microphone is blocked. Allow it for this site in your browser or phone settings, then try again.",
    nomic: "No microphone was found, or another app is using it.",
    network: "Voice typing needs an internet connection.",
    lang: "This language is not supported for voice typing.",
    stopped: "Voice typing stopped. Try again.",
    gaveup: "The microphone keeps stopping. Try again, or use the microphone key on your keyboard.",
    nosupport: "Voice typing is not available in this browser. Use the microphone key on your phone keyboard, or open the app in Chrome.",
    busy: "Wait for the answer first.",
    say: "Say something. Your words appear here.",
    privacy: "Your browser turns your voice into words. spaceXBot does not record or keep the audio."
  };
  var LABEL = { starting: "Starting the microphone", listening: "Listening", transcribing: "Transcribing", full: "Time is up. Send or cancel." };

  function fmtTime(s) { s = Math.max(0, Math.floor(Number(s) || 0)); var m = Math.floor(s / 60), r = s % 60; return m + ":" + (r < 10 ? "0" : "") + r; }
  /* loudness 0..1 from a time-domain buffer (128 = silence) */
  function rms(buf) {
    if (!buf || !buf.length) return 0;
    var s = 0, i, v; for (i = 0; i < buf.length; i++) { v = (buf[i] - 128) / 128; s += v * v; }
    return Math.min(1, Math.sqrt(s / buf.length) * 4);
  }
  /* n bar heights 0..1 from frequency data: bins 1..40 hold the human voice */
  function spectrumBars(freq, n) {
    var out = [], lo = 1, hi = Math.min((freq && freq.length) || 0, 40), span = (hi - lo) / n, k, i, a, b, s, c;
    for (k = 0; k < n; k++) {
      if (hi <= lo) { out.push(0); continue; }
      a = Math.floor(lo + k * span); b = Math.max(a + 1, Math.floor(lo + (k + 1) * span)); s = 0; c = 0;
      for (i = a; i < b && i < hi; i++) { s += freq[i]; c++; }
      out.push(Math.min(1, (c ? s / c : 0) / 255 * 1.5));
    }
    return out;
  }
  function cleanText(t, max) {
    t = String(t == null ? "" : t).replace(/\s+/g, " ").trim(); max = max || LIM.maxChars;
    if (t.length <= max) return t;
    t = t.slice(0, max); var sp = t.lastIndexOf(" "); return (sp > max * 0.8 ? t.slice(0, sp) : t).trim();
  }
  function joinTyped(typed, spoken) { return cleanText([String(typed || "").trim(), String(spoken || "").trim()].filter(Boolean).join(" ")); }
  /* One recording can be several recognition sessions (the browser stops after a silence and we start it again). Each session reports ALL its results every time,
     so the text is rebuilt from the list, never added up: that is what stops repeated words on phones. */
  function makeTranscript() {
    var done = [], fin = "", inter = "";
    function clean(a) { return cleanText(a.filter(Boolean).join(" ")); }
    return {
      begin: function () { fin = ""; inter = ""; },
      update: function (list) {
        var f = [], i = [], k, r; list = list || [];
        for (k = 0; k < list.length; k++) { r = list[k]; if (!r || !String(r.t || "").trim()) continue; (r.f ? f : i).push(String(r.t).trim()); }
        fin = f.join(" "); inter = i.join(" ");
      },
      end: function () { var t = clean([fin, inter]); if (t) done.push(t); fin = ""; inter = ""; },
      parts: function () { return { done: done.join(" "), fin: fin, inter: inter }; },
      text: function () { return clean([done.join(" "), fin, inter]); },
      clear: function () { done = []; fin = ""; inter = ""; }
    };
  }
  function errorWords(code) {
    var c = String(code || "");
    if (c === "no-speech" || c === "aborted") return { say: "", fatal: false };
    if (c === "not-allowed" || c === "service-not-allowed") return { say: SAY.blocked, fatal: true };
    if (c === "audio-capture") return { say: SAY.nomic, fatal: true };
    if (c === "network") return { say: SAY.network, fatal: true };
    if (c === "language-not-supported") return { say: SAY.lang, fatal: true };
    return { say: SAY.stopped, fatal: true };
  }
  /* what to do when the browser's recognition ends by itself: restart, or stop */
  function nextAfterEnd(s) {
    if (s.stopping || s.halted) return "done";
    if (s.elapsed >= LIM.maxSec || s.restarts >= LIM.restartMax) return "full";
    if (s.quick >= LIM.quickEnds) return "gaveup";
    return "restart";
  }
  function supportOf(w) {
    w = w || {}; var n = w.navigator || {};
    return { sr: w.SpeechRecognition || w.webkitSpeechRecognition || null, media: !!(n.mediaDevices && n.mediaDevices.getUserMedia) };
  }
  function label(p) { return LABEL[p] || LABEL.listening; }

  var API = { LIM: LIM, SAY: SAY, fmtTime: fmtTime, rms: rms, spectrumBars: spectrumBars, cleanText: cleanText, joinTyped: joinTyped, makeTranscript: makeTranscript, errorWords: errorWords, nextAfterEnd: nextAfterEnd, supportOf: supportOf, label: label };
  if (typeof module !== "undefined" && module.exports) module.exports = API;

  var doc = root.document; if (!doc || !doc.getElementById) return;
  var input = doc.getElementById("cxIn"), send = doc.getElementById("cxSend"), chat = root.sxChat;
  if (!input || !send || !chat) return;
  var box = input.closest ? input.closest(".cx-box") : null, row = send.parentNode;
  if (!box || !row) return;

  /* ---------- look: the site's own variables only ---------- */
  var CSS = [
    ".cxv-mic{flex:none;width:42px;height:42px;border-radius:50%;border:2px solid var(--line);background:var(--surface);color:var(--fg);display:grid;place-items:center;padding:0;transition:transform .15s var(--spring),border-color .2s,background .2s}",
    ".cxv-mic:hover{border-color:var(--sky);background:var(--sky-soft)}.cxv-mic:active{transform:scale(.92)}.cxv-mic[disabled]{opacity:.45}",
    ".cxv-mic svg,.cxv-x svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}",
    ".cxv-rec{display:none;align-items:center;gap:10px;min-height:48px}",
    ".cx-box.cxv-on>:not(.cxv-rec){display:none!important}.cx-box.cxv-on>.cxv-rec{display:flex}.cx-box.cxv-on{border-color:var(--green)}",
    ".cxv-x{flex:none;width:42px;height:42px;border-radius:50%;border:2px solid var(--line);background:var(--surface);color:var(--fg);display:grid;place-items:center;padding:0}",
    ".cxv-x:active{background:var(--surface2)}",
    ".cxv-wave{flex:1;min-width:0;display:flex;align-items:center;justify-content:space-between;gap:3px;height:40px;overflow:hidden}",
    ".cxv-wave i{flex:1 1 0;min-width:2px;max-width:6px;height:100%;border-radius:3px;background:var(--green);transform:scaleY(.08);transition:transform .09s linear}",
    ".cxv-time{flex:none;min-width:38px;text-align:right;font-weight:900;font-variant-numeric:tabular-nums}",
    ".cxv-ok{flex:none;width:42px;height:42px;border-radius:50%;border:2px solid var(--green);background:var(--green);color:var(--on-green);display:grid;place-items:center;padding:0;box-shadow:0 3px 0 var(--green-d)}",
    ".cxv-ok:active{transform:translateY(2px);box-shadow:0 0 0 var(--green-d)}.cxv-ok svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:2.6;stroke-linecap:round;stroke-linejoin:round}",
    ".cxv-ov{position:fixed;left:0;right:0;top:0;bottom:var(--cxv-b,0px);z-index:45;overflow:hidden;display:grid;place-items:center;padding:18px;background:color-mix(in srgb,var(--bg) 80%,transparent);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}",
    ".cxv-ov[hidden]{display:none}",
    ".cxv-card{width:min(420px,100%);max-height:100%;overflow:auto;display:grid;gap:14px;justify-items:center;text-align:center;background:var(--surface);border:2px solid var(--line);border-radius:26px;padding:22px 18px;box-shadow:var(--shadow-lg);animation:rise .4s var(--ease) both}",
    ".cxv-state{display:flex;align-items:center;gap:9px;font-weight:900;font-size:15px}",
    ".cxv-dot{width:10px;height:10px;border-radius:50%;background:var(--bad);animation:cxvp 1.2s ease-in-out infinite}",
    ".cxv-ov.cxv-ph-transcribing .cxv-dot{background:var(--green)}.cxv-ov.cxv-ph-full .cxv-dot,.cxv-ov.cxv-ph-starting .cxv-dot{animation:none;background:var(--muted)}",
    "@keyframes cxvp{0%,100%{opacity:1;transform:scale(1)}50%{opacity:.35;transform:scale(.7)}}",
    ".cxv-bars{display:flex;align-items:center;justify-content:center;gap:6px;height:84px}",
    ".cxv-bars i{width:8px;height:100%;border-radius:5px;background:var(--green);transform:scaleY(.1);transition:transform .09s linear}",
    ".cxv-txt{width:100%;max-height:30vh;overflow:auto;font-weight:700;line-height:1.45;overflow-wrap:anywhere;text-align:left;min-height:2.9em}",
    ".cxv-txt .f{color:var(--fg)}.cxv-txt .i{color:var(--muted)}",
    ".cxv-hint{font-size:12px;color:var(--muted);font-weight:700}",
    ".cxv-note{font-size:13px;font-weight:800;color:var(--bad);padding:4px 6px 0}.cxv-note[hidden]{display:none}",
    "@media (prefers-reduced-motion:reduce){.cxv-wave i,.cxv-bars i{transition:none}.cxv-dot,.cxv-card{animation:none}}"
  ].join("\n");
  var st = doc.createElement("style"); st.textContent = CSS; doc.head.appendChild(st);

  var ICON = {
    mic: '<svg viewBox="0 0 24 24"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>',
    x: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    up: '<svg viewBox="0 0 24 24"><path d="M12 19V5M5 12l7-7 7 7"/></svg>'
  };
  function el(tag, cls, text) { var e = doc.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function icon(btn, k) { btn.innerHTML = ICON[k]; }          /* only the fixed icon strings above */
  function bars(parent, n) { var a = [], i; for (i = 0; i < n; i++) { var b = el("i"); parent.appendChild(b); a.push(b); } return a; }

  var mic = el("button", "cxv-mic"); mic.type = "button"; mic.setAttribute("aria-label", "Voice input"); mic.title = "Voice input"; icon(mic, "mic");
  row.insertBefore(mic, send);
  var rec = el("div", "cxv-rec"), bX = el("button", "cxv-x"), wave = el("div", "cxv-wave"), clock = el("span", "cxv-time", "0:00"), bOk = el("button", "cxv-ok");
  bX.type = "button"; bX.setAttribute("aria-label", "Cancel voice input"); icon(bX, "x");
  bOk.type = "button"; bOk.setAttribute("aria-label", "Send what I said"); icon(bOk, "up");
  var waveBars = bars(wave, LIM.wave);
  rec.appendChild(bX); rec.appendChild(wave); rec.appendChild(clock); rec.appendChild(bOk); box.appendChild(rec);
  var noteEl = el("div", "cxv-note"); noteEl.hidden = true; noteEl.setAttribute("role", "status"); (box.parentNode || box).appendChild(noteEl);
  var noteT = 0;
  function note(msg) { noteEl.textContent = msg || ""; noteEl.hidden = !msg; clearTimeout(noteT); if (msg) noteT = setTimeout(function () { noteEl.hidden = true; }, 8000); }

  /* ---------- the recording ---------- */
  var active = false, closing = false, phase = "starting", typed = "", tr = makeTranscript();
  var ov, stateEl, txtEl, ovBars, stream, ac, an, tbuf, fbuf, raf = 0, tick = 0, t0 = 0, frameN = 0;
  var recog, onEndCb = null, stopT = 0, restarts = 0, quick = 0, startedAt = 0, gotText = false, halted = false, sim = false, fellBack = false, energy = 0, lv = 0, lastWords = 0;
  var hist = []; for (var h = 0; h < LIM.wave; h++) hist.push(0);
  var android = /Android/i.test((root.navigator && root.navigator.userAgent) || "");

  function setPhase(p) { phase = p; if (!ov) return; ov.className = "cxv-ov cxv-ph-" + p; stateEl.textContent = label(p); }
  function paintText() {
    var p = tr.parts(), f = [p.done, p.fin].filter(Boolean).join(" ");
    txtEl.textContent = "";
    if (!f && !p.inter) { txtEl.appendChild(el("span", "i", SAY.say)); return; }
    if (f) txtEl.appendChild(el("span", "f", f));
    if (p.inter) txtEl.appendChild(el("span", "i", (f ? " " : "") + p.inter));
    txtEl.scrollTop = txtEl.scrollHeight;
  }
  function paintBars(list, set) { for (var i = 0; i < set.length; i++) set[i].style.transform = "scaleY(" + Math.max(0.08, Math.min(1, list[i] || 0)).toFixed(3) + ")"; }
  function place() { var r = box.getBoundingClientRect(); doc.documentElement.style.setProperty("--cxv-b", Math.max(0, Math.round((root.innerHeight || 0) - r.top + 8)) + "px"); }
  function frame() {
    if (!active) return;
    var nb = [], i;
    if (an && !halted) { an.getByteTimeDomainData(tbuf); an.getByteFrequencyData(fbuf); lv = lv * 0.55 + rms(tbuf) * 0.45; nb = spectrumBars(fbuf, LIM.bars); }
    else if (!halted) { energy *= 0.92; lv = lv * 0.55 + Math.min(1, energy * 0.9 + 0.04 * Math.random()) * 0.45; for (i = 0; i < LIM.bars; i++) nb.push(lv * (0.45 + 0.55 * Math.random())); }
    else { lv = 0; for (i = 0; i < LIM.bars; i++) nb.push(0); }
    if ((frameN++ & 1) === 0) { hist.push(lv); hist.shift(); }
    paintBars(hist, waveBars); if (ovBars) paintBars(nb, ovBars);
    if (phase === "transcribing" && Date.now() - lastWords > 1400) setPhase("listening");
    if ((frameN & 15) === 0) place();
    raf = (root.requestAnimationFrame || function (f) { return setTimeout(f, 33); })(frame);
  }
  function openUI() {
    ov = el("div", "cxv-ov cxv-ph-starting"); ov.setAttribute("role", "dialog"); ov.setAttribute("aria-label", "Voice input");
    var card = el("div", "cxv-card"), s = el("div", "cxv-state"), dot = el("span", "cxv-dot"), bw = el("div", "cxv-bars");
    stateEl = el("span", "", label("starting")); s.appendChild(dot); s.appendChild(stateEl); stateEl.setAttribute("aria-live", "polite");
    ovBars = bars(bw, LIM.bars); txtEl = el("div", "cxv-txt");
    card.appendChild(s); card.appendChild(bw); card.appendChild(txtEl);
    card.appendChild(el("div", "cxv-hint", "Tap the green arrow to send, or the X to cancel.")); card.appendChild(el("div", "cxv-hint", SAY.privacy));
    ov.appendChild(card); doc.body.appendChild(ov); paintText(); place();
    box.classList.add("cxv-on"); mic.disabled = true; clock.textContent = "0:00";
    try { bOk.focus(); } catch (e) {}
  }
  function stopMedia() {
    try { if (stream) stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {}
    try { if (ac && ac.close) ac.close(); } catch (e) {}
    stream = null; ac = null; an = null;
  }
  function stopSR(abort) {
    var r = recog; recog = null; if (!r) return;
    r.onresult = r.onerror = r.onend = r.onstart = r.onsoundstart = r.onspeechstart = r.onaudiostart = null;
    try { if (abort && r.abort) r.abort(); else r.stop(); } catch (e) {}
  }
  function teardown() {
    active = false; closing = false; halted = false; clearInterval(tick); clearTimeout(stopT);
    if (raf && root.cancelAnimationFrame) root.cancelAnimationFrame(raf); raf = 0;
    stopSR(true); stopMedia(); onEndCb = null;
    if (ov && ov.parentNode) ov.parentNode.removeChild(ov); ov = stateEl = txtEl = ovBars = null;
    box.classList.remove("cxv-on"); mic.disabled = false; doc.documentElement.style.removeProperty("--cxv-b");
  }
  function fire() { try { input.dispatchEvent(new root.Event("input", { bubbles: true })); } catch (e) {} }
  function fail(msg) {
    var spoken = tr.text(), t = typed; teardown();
    if (spoken) { input.value = joinTyped(t, spoken); fire(); }          /* words already heard are never lost */
    note(msg);
  }
  function cancel() { if (!active) return; teardown(); try { input.focus({ preventScroll: true }); } catch (e) {} }

  function newSession() {
    var SR = supportOf(root).sr; if (!SR || !active) return;
    var r = new SR(); recog = r; tr.begin(); startedAt = Date.now(); gotText = false;
    r.lang = (chat.voiceLang || (root.navigator && root.navigator.language) || "en-US"); r.interimResults = true; r.maxAlternatives = 1;
    r.continuous = !android;          /* phones repeat words in continuous mode: there we restart after every pause instead */
    r.onaudiostart = r.onsoundstart = r.onspeechstart = function () { energy = 1; };
    r.onresult = function (e) {
      var list = [], k, res; energy = 1;
      for (k = 0; k < e.results.length; k++) { res = e.results[k]; list.push({ t: res[0] && res[0].transcript, f: !!res.isFinal }); }
      tr.update(list); gotText = true; lastWords = Date.now(); if (phase !== "full") setPhase("transcribing"); paintText();
    };
    r.onerror = function (e) {
      var code = e && e.error, w = errorWords(code);
      if (code === "audio-capture" && an && !fellBack) { fellBack = true; sim = true; stopMedia(); stopSR(true); setTimeout(newSession, 150); return; }          /* the phone gave the microphone to speech only: keep the words, animate the bars from them */
      if (w.fatal) fail(w.say);
    };
    r.onend = function () {
      if (recog !== r) return; tr.end(); recog = null; paintText();
      if (onEndCb) { var cb = onEndCb; onEndCb = null; clearTimeout(stopT); cb(); return; }
      quick = (!gotText && Date.now() - startedAt < LIM.quickMs) ? quick + 1 : 0; restarts++;
      var next = nextAfterEnd({ stopping: closing, halted: halted, elapsed: (Date.now() - t0) / 1000, restarts: restarts, quick: quick });
      if (next === "restart") setTimeout(newSession, 120);
      else if (next === "full") toFull();
      else if (next === "gaveup") fail(SAY.gaveup);
    };
    try { r.start(); } catch (e) { fail(SAY.stopped); }
  }
  function toFull() { halted = true; clearInterval(tick); stopSR(false); stopMedia(); setPhase("full"); }
  function begin() {
    if (!active) return;
    t0 = Date.now(); tick = setInterval(function () { var s = (Date.now() - t0) / 1000; clock.textContent = fmtTime(s); if (s >= LIM.maxSec && !halted) toFull(); }, 250);
    setPhase("listening"); raf = (root.requestAnimationFrame || function (f) { return setTimeout(f, 33); })(frame); newSession();
  }
  function start() {
    if (active) return;
    var sup = supportOf(root);
    if (!sup.sr) { note(SAY.nosupport); return; }
    if (chat.busy && chat.busy()) { note(SAY.busy); return; }
    note(""); active = true; closing = false; halted = false; sim = false; fellBack = false; restarts = 0; quick = 0; energy = 0; lv = 0; frameN = 0; typed = input.value; tr = makeTranscript();
    for (var h2 = 0; h2 < hist.length; h2++) hist[h2] = 0;
    openUI(); setPhase("starting");
    if (!sup.media) { sim = true; begin(); return; }
    root.navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } }).then(function (s) {
      if (!active) { try { s.getTracks().forEach(function (t) { t.stop(); }); } catch (e) {} return; }
      stream = s;
      try {
        var AC = root.AudioContext || root.webkitAudioContext; ac = new AC(); if (ac.resume) ac.resume();
        an = ac.createAnalyser(); an.fftSize = 256; ac.createMediaStreamSource(s).connect(an); tbuf = new Uint8Array(an.fftSize); fbuf = new Uint8Array(an.frequencyBinCount);
      } catch (e) { an = null; sim = true; }
      begin();
    }, function (e) {
      if (!active) return;
      if (e && (e.name === "NotAllowedError" || e.name === "SecurityError")) { fail(SAY.blocked); return; }
      if (e && e.name === "NotFoundError") { fail(SAY.nomic); return; }
      sim = true; begin();          /* any other trouble: still try the speech service, with an animated bar */
    });
  }
  function sendNow() {
    if (!active || closing) return; closing = true;
    var go = function () {
      var spoken = tr.text(), t = typed; teardown();
      if (!cleanText(spoken)) { note(SAY.none); return; }
      input.value = joinTyped(t, spoken); fire(); chat.send();
    };
    if (!recog) { go(); return; }
    onEndCb = go; stopT = setTimeout(function () { if (onEndCb) { var cb = onEndCb; onEndCb = null; tr.end(); stopSR(true); cb(); } }, LIM.stopWaitMs);
    try { recog.stop(); } catch (e) { var cb2 = onEndCb; onEndCb = null; clearTimeout(stopT); tr.end(); cb2(); }
  }

  mic.addEventListener("click", start);
  bX.addEventListener("click", cancel);
  bOk.addEventListener("click", sendNow);
  doc.addEventListener("keydown", function (e) {
    if (!active) return;
    if (e.key === "Escape") { e.preventDefault(); cancel(); }
    else if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); sendNow(); }
  });
  root.addEventListener("hashchange", function () { if (active && root.location.hash !== "#chat") cancel(); });          /* the microphone never stays on in another tab */
  doc.addEventListener("visibilitychange", function () { if (active && doc.hidden) cancel(); });
  root.addEventListener("pagehide", function () { if (active) cancel(); });
  root.addEventListener("resize", function () { if (active) place(); });

  chat.voice = { start: start, send: sendNow, cancel: cancel, active: function () { return active; } };
})(typeof window !== "undefined" ? window : this);

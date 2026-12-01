/* CH10: the talking cartoon. It is the website's OWN mascot (the #mk symbol): nothing is drawn here, it is only moved with CSS.
   Four states: idle (gentle float), listening (grows and shrinks with your voice level), thinking (a slow sway while the answer is awaited), talking (a lively bounce while the answer arrives).
   Where it shows: the big cartoon on the empty chat, a cartoon in the voice box, and the small avatar of the answer being written.
   Inputs: chat.js calls window.sxChat.onPhase("idle"|"thinking"|"talking"); chat_voice.js calls window.sxChat.onVoice("listening"|"idle") and gives voiceLevel().
   CH11 (spoken replies) can give window.sxChat.talkLevel() (0..1) and the talking cartoon will follow the speech instead of the fixed bounce.
   The controller (make) has no page code in it, so node tests can run it with fakes. Reduced motion: no movement at all. */
(function () {
  "use strict";
  function clamp(v) { v = +v; return v > 0 ? (v < 1 ? v : 1) : 0; }

  function make(env) {
    var S = {}, phase = "idle", voice = "idle", cur = "idle", lv = 0, raf = null;
    function pick() { return voice === "listening" ? "listening" : phase === "talking" ? "talking" : phase === "thinking" ? "thinking" : "idle"; }
    function follows() { return cur === "listening" || (cur === "talking" && !!env.hasTalk && !!env.hasTalk()); }
    function level() {
      if (cur === "listening") return clamp(env.voiceLevel());
      if (cur === "talking" && env.hasTalk && env.hasTalk()) { var t = env.talkLevel(); return t == null ? null : clamp(t); }
      return null;
    }
    function apply() {
      var l = follows() ? lv : null;
      env.targets().forEach(function (t) { t.set(cur, l); });
    }
    function loop() {
      raf = null;
      var l = level(); if (l != null) lv = Math.max(l, lv * 0.88);          /* rises at once, falls softly */
      apply();
      if (follows()) raf = env.raf(loop);
    }
    function update() {
      var n = pick(); if (n !== cur) { cur = n; lv = 0; }
      if (follows() && raf == null) raf = env.raf(loop);
      else if (!follows() && raf != null) { env.caf(raf); raf = null; }
      apply();
    }
    S.setPhase = function (p) { phase = p === "thinking" || p === "talking" ? p : "idle"; update(); };
    S.setVoice = function (v) { voice = v === "listening" ? "listening" : "idle"; update(); };
    S.refresh = update;
    S.state = function () { return cur; };
    S.pick = pick;
    return S;
  }

  var API = { make: make, clamp: clamp };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window === "undefined" || typeof document === "undefined" || !window.sxChat) return;

  /* ---------------- the page ---------------- */
  var sx = window.sxChat, NS = "http://www.w3.org/2000/svg";
  var CSS = [
    ".cx-vpet{width:104px;height:104px;transform-origin:50% 90%}",
    ".cx-pet,.cx-vpet,.cx-av .mk{transform-origin:50% 90%}",
    "@keyframes cxthink{0%,100%{transform:rotate(-6deg) translateY(0)}50%{transform:rotate(6deg) translateY(-3px)}}",
    "@keyframes cxtalk{0%,100%{transform:scale(1,1)}50%{transform:scale(1.07,.93)}}",
    ".cx-pet[data-st=thinking],.cx-vpet[data-st=thinking],.cx-av .mk[data-st=thinking]{animation:cxthink 1.8s ease-in-out infinite}",
    ".cx-pet[data-st=talking],.cx-vpet[data-st=talking],.cx-av .mk[data-st=talking]{animation:cxtalk .5s ease-in-out infinite}",
    ".cx-pet[data-st=listening],.cx-vpet[data-st=listening],.cx-pet[data-lv],.cx-vpet[data-lv],.cx-av .mk[data-lv]{animation:none;transform:scale(calc(1 + var(--lv,0) * .24))}",
    "@media (prefers-reduced-motion:reduce){.cx-pet[data-st],.cx-vpet[data-st],.cx-av .mk[data-st]{animation:none!important;transform:none!important}}"
  ].join("\n");
  var st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);

  var vpet = null;
  (function () {                                                          /* the website's own mascot again, by reference: <use href="#mk"> */
    var mid = document.querySelector(".cx-vo .cx-vmid"); if (!mid) return;
    vpet = document.createElementNS(NS, "svg"); vpet.setAttribute("class", "mk cx-vpet"); vpet.setAttribute("aria-hidden", "true");
    var u = document.createElementNS(NS, "use"); u.setAttribute("href", "#mk"); vpet.appendChild(u); mid.insertBefore(vpet, mid.firstChild);
  })();

  function paint(e, state, l) {
    if (!e) return;
    e.setAttribute("data-st", state);
    if (l == null) { e.removeAttribute("data-lv"); e.style.removeProperty("--lv"); } else { e.setAttribute("data-lv", "1"); e.style.setProperty("--lv", l.toFixed(3)); }
  }
  function clear(e) { if (e) { e.removeAttribute("data-st"); e.removeAttribute("data-lv"); e.style.removeProperty("--lv"); } }
  var ctl = make({
    voiceLevel: function () { return sx.voiceLevel ? sx.voiceLevel() : 0; },
    hasTalk: function () { return typeof sx.talkLevel === "function"; }, talkLevel: function () { return sx.talkLevel(); },          /* CH11 may add this later: looked up each time */
    raf: function (f) { return requestAnimationFrame(f); }, caf: function (h) { cancelAnimationFrame(h); },
    targets: function () {
      var big = document.querySelector(".cx-pet"), avs = document.querySelectorAll("#cxList .cx-av .mk"), last = avs.length ? avs[avs.length - 1] : null;
      return [
        { set: function (s, l) { paint(big, s, l); } },
        { set: function (s, l) { paint(vpet, s, l); } },
        { set: function (s, l) { for (var i = 0; i < avs.length; i++) clear(avs[i]); if (s === "thinking" || s === "talking") paint(last, s, l); } }          /* only the answer being written moves its avatar */
      ];
    }
  });
  var prevPhase = sx.onPhase, prevVoice = sx.onVoice;
  sx.onPhase = function (p) { if (prevPhase) prevPhase(p); ctl.setPhase(p); };
  sx.onVoice = function (v) { if (prevVoice) prevVoice(v); ctl.setVoice(v); };
  sx.petState = ctl.state;
  ctl.refresh();
})();

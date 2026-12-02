/* CH7: the Confirm card. The chat only PROPOSES a change; nothing changes until the person taps Confirm here.
   The card words come from the server (built from its short list), shown with textContent only. Plugs in as window.sxChat.card(spec); chat_net.js calls it when the server sends an {act} event.
   Tap Confirm -> POST /api/chat/act {id}; tap Cancel -> POST /api/chat/act {id, cancel: true}. After a tap both buttons go away: one tap, one answer. */
(function () {
  "use strict";
  if (typeof window === "undefined" || !window.sxChat || !window.SXA) return;
  var CSS = [
    ".cx-act{display:grid;gap:8px;margin-top:8px;padding:12px 14px;border:2px solid var(--line);border-radius:18px;background:var(--surface);max-width:420px;white-space:normal}",
    ".cx-act b{font-weight:900}",
    ".cx-act .cx-ch{display:flex;align-items:center;gap:8px;font-weight:800;flex-wrap:wrap}",
    ".cx-act .cx-ch s{color:var(--muted)}",
    ".cx-act .cx-warn{color:var(--muted);font-weight:700;font-size:14px}",
    ".cx-act .cx-btns{display:flex;gap:8px}",
    ".cx-act button{border-radius:999px;padding:9px 16px;font-weight:900;font:inherit;border:2px solid var(--line);background:var(--surface2);color:var(--fg)}",
    ".cx-act button.ok{border-color:var(--green);background:var(--green);color:var(--on-green);box-shadow:0 3px 0 var(--green-d)}",
    ".cx-act button:disabled{opacity:.5}"
  ].join("\n");
  var S = document.createElement("style"); S.textContent = CSS; document.head.appendChild(S);

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = String(text); return e; }
  function post(body) {
    return window.SXA.token().then(function (t) {
      var h = { "Content-Type": "application/json" }; if (t) h.Authorization = "Bearer " + t;
      return fetch("/api/chat/act", { method: "POST", headers: h, body: JSON.stringify(body) });
    }).then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, j: j }; }); });
  }

  function card(spec) {
    if (!spec || typeof spec !== "object" || typeof spec.id !== "string") return null;
    var m = window.sxChat.add("bot", ""), t = m.querySelector(".cx-t");
    var c = el("div", "cx-act");
    c.appendChild(el("b", "", spec.title || "Change"));
    if (spec.from || spec.to) { var ch = el("div", "cx-ch"); ch.appendChild(el("s", "", spec.from)); ch.appendChild(el("span", "", "\u2192")); ch.appendChild(el("span", "", spec.to)); c.appendChild(ch); }
    if (Array.isArray(spec.lines)) spec.lines.slice(0, 12).forEach(function (x) { c.appendChild(el("div", "cx-warn", x)); });          /* CH13: the Strategy Lab summary, one line each, textContent only */
    if (spec.warn) c.appendChild(el("div", "cx-warn", spec.warn));
    var out = el("div", "cx-warn"); out.hidden = true;
    var row = el("div", "cx-btns"), ok = el("button", "ok", "Confirm"), no = el("button", "", "Cancel"); ok.type = no.type = "button";
    function go(body, wait) {
      ok.disabled = no.disabled = true; out.hidden = false; out.textContent = wait;
      post(body).then(function (r) { row.remove(); out.textContent = (r.j && (r.j.text || r.j.error)) || (r.ok ? "Done." : "Something went wrong. Nothing was changed."); },
                      function () { row.remove(); out.textContent = "No connection. Nothing was changed. Ask me again."; });
    }
    ok.addEventListener("click", function () { go({ id: spec.id }, (typeof spec.wait === "string" && spec.wait) || "Saving..."); });
    no.addEventListener("click", function () { go({ id: spec.id, cancel: true }, "Cancelling..."); });
    if (!spec.info) { row.appendChild(ok); row.appendChild(no); c.appendChild(row); }          /* CH13: an information card (why there is no strategy card) has no buttons */
    c.appendChild(out); t.appendChild(c);
    return c;
  }
  window.sxChat.card = card;
})();

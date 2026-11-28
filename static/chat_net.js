/* CH3: the chat talks to the server. Plugs into window.sxChat.setReply (chat.js) and streams the answer into one bubble as it arrives.
   Sends only the typed conversation (the last 20 messages, kept here in the page; New chat clears them). Attachments are NOT sent yet (CH6).
   The token comes from SXA.token(); nothing is kept in storage. Answers are written with textContent in chat.js, never as HTML. */
(function () {
  "use strict";
  var MAXH = 20, hist = [];

  /* Server-sent events: text in, {events, rest} out. A half-finished event waits in rest for the next piece. */
  function parseSSE(buf) {
    var parts = String(buf).split("\n\n"), rest = parts.pop(), ev = [];
    parts.forEach(function (p) {
      p.split("\n").forEach(function (l) {
        if (l.indexOf("data:") !== 0) return;
        try { var o = JSON.parse(l.slice(5)); if (o && typeof o === "object" && !Array.isArray(o)) ev.push(o); } catch (e) {}
      });
    });
    return { events: ev, rest: rest };
  }
  function trim(h) { return h.length > MAXH ? h.slice(h.length - MAXH) : h; }
  function remember(user, answer) { hist = trim(hist.concat([{ role: "user", content: user }, { role: "assistant", content: answer }])); }
  function failWords(status, j) {
    if (j && j.error) return j.error;
    if (status === 401) return "Sign in again to use the chat.";
    if (status === 402) return "The chat is for paid plans.";
    return "The chat could not answer (" + status + "). Try again in a moment.";
  }

  function reply(text, files, onChunk) {
    text = String(text || "").trim();
    if (!text) return Promise.resolve("Type your question too. I cannot read attachments yet.");
    var msgs = trim(hist.concat([{ role: "user", content: text }])), acc = "", err = "";
    return window.SXA.token().then(function (t) {
      var h = { "Content-Type": "application/json" }; if (t) h.Authorization = "Bearer " + t;
      return fetch("/api/chat", { method: "POST", headers: h, body: JSON.stringify({ messages: msgs }) });
    }).then(function (res) {
      if (!res.ok) return res.json().catch(function () { return {}; }).then(function (j) { throw new Error(failWords(res.status, j)); });
      function take(events) { events.forEach(function (o) { if (typeof o.t === "string") { acc += o.t; if (onChunk) onChunk(o.t); } else if (typeof o.error === "string") err = o.error; }); }
      if (!res.body || !res.body.getReader) return res.text().then(function (all) { take(parseSSE(all + "\n\n").events); });
      var rd = res.body.getReader(), dec = new TextDecoder("utf-8"), rest = "";
      function pump() {
        return rd.read().then(function (r) {
          if (r.done) { take(parseSSE(rest + dec.decode() + "\n\n").events); return; }
          var p = parseSSE(rest + dec.decode(r.value, { stream: true })); rest = p.rest; take(p.events); return pump();
        });
      }
      return pump();
    }).then(function () {
      if (!acc && err) throw new Error(err);
      if (!acc) throw new Error("I have no answer for that yet.");
      remember(text, acc);                                         /* only a finished answer joins the conversation */
      if (err && onChunk) onChunk("\n\n" + err);
      return acc;
    });
  }

  var API = { parseSSE: parseSSE, reply: reply, history: function () { return hist.slice(); }, reset: function () { hist = []; }, MAXH: MAXH };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window !== "undefined" && window.sxChat && window.SXA) {
    window.sxChat.setReply(reply);
    window.sxChat.onReset = function () { hist = []; };
  }
})();

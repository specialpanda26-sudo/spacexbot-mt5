/* CH3: the chat talks to the server. Plugs into window.sxChat.setReply (chat.js) and streams the answer into one bubble as it arrives.
   Sends the typed conversation (the last 20 messages, kept here in the page; New chat clears them). CH6: attachments go with the message that carries them only: text files and
   pastes as `docs`, pictures (shrunk here to 1280 px JPEG) as `images`, one PDF as `pdfs` (base64). Nothing is kept: the conversation memory holds only the typed words.
   The token comes from SXA.token(); nothing is kept in storage. Answers are written with textContent in chat.js, never as HTML. */
(function () {
  "use strict";
  var MAXH = 20, MAXF = 40, hist = [], full = [];          /* CH8: full = the whole typed conversation (up to 40) that is saved; hist = the last 20 the model gets */
  var LIM = { docs: 3, images: 3, pdfs: 1, pdfBytes: 6000000, long: 1280 };          /* CH6: same numbers as backend/chatattach.py and chatfence.py */
  var H = {};                                                                          /* CH6: the two browser helpers; tests replace them */

  /* CH6: a picture file -> base64 JPEG, long side <= 1280 (canvas). Resolves to the base64 text without the data: prefix. */
  H.shrink = function (file) {
    return new Promise(function (ok, no) {
      var bad = function () { no(new Error("I could not read that picture. Use a JPEG, PNG or WebP.")); };
      function draw(src, w, h) {
        try {
          var k = Math.min(1, LIM.long / Math.max(w, h)), c = document.createElement("canvas");
          c.width = Math.max(1, Math.round(w * k)); c.height = Math.max(1, Math.round(h * k));
          var x = c.getContext("2d"); x.fillStyle = "#fff"; x.fillRect(0, 0, c.width, c.height); x.drawImage(src, 0, 0, c.width, c.height);
          ok(c.toDataURL("image/jpeg", 0.75).split(",")[1]);
        } catch (e) { bad(); }
      }
      if (window.createImageBitmap) { createImageBitmap(file).then(function (b) { draw(b, b.width, b.height); }, bad); return; }
      var u = URL.createObjectURL(file), im = new Image();
      im.onload = function () { URL.revokeObjectURL(u); draw(im, im.naturalWidth, im.naturalHeight); };
      im.onerror = function () { URL.revokeObjectURL(u); bad(); };
      im.src = u;
    });
  };
  /* CH6: a file -> base64 text of its bytes */
  H.b64 = function (file) {
    return file.arrayBuffer().then(function (buf) {
      var a = new Uint8Array(buf), s = "";
      for (var i = 0; i < a.length; i += 8192) s += String.fromCharCode.apply(null, a.subarray(i, i + 8192));
      return btoa(s);
    });
  };

  /* CH6: the chips -> {docs, images, pdfs} for the server, or a rejected promise with plain words. */
  function payload(files) {
    var docs = [], pics = [], pdfs = [];
    (files || []).forEach(function (f) {
      if (!f) return;
      if ((f.kind === "text" || f.kind === "paste") && typeof f.text === "string") docs.push({ name: f.name || "notes.txt", kind: f.kind, text: f.text });
      else if ((f.kind === "image" || f.kind === "photo") && f.file) pics.push(f);
      else if (f.kind === "pdf" && f.file) pdfs.push(f);
    });
    if (pdfs.length > LIM.pdfs) return Promise.reject(new Error("You can attach " + LIM.pdfs + " PDF at a time."));
    if (pics.length > LIM.images) return Promise.reject(new Error("You can attach up to " + LIM.images + " pictures at a time."));
    if (docs.length + pdfs.length > LIM.docs) return Promise.reject(new Error("You can attach up to " + LIM.docs + " documents at once."));
    for (var i = 0; i < pdfs.length; i++) if ((pdfs[i].file.size || 0) > LIM.pdfBytes) return Promise.reject(new Error("That PDF is bigger than 6 MB. Attach a smaller one, or photos of the pages."));
    var out = {};
    if (docs.length) out.docs = docs;
    return Promise.all(pics.map(function (f) { return H.shrink(f.file); })).then(function (a) {
      if (a.length) out.images = a.map(function (d) { return { data: d }; });
      return Promise.all(pdfs.map(function (f) { return H.b64(f.file).then(function (d) { return { name: f.name || "file.pdf", data: d }; }); }));
    }).then(function (p) { if (p.length) out.pdfs = p; return out; });
  }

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
  function remember(user, answer) {
    hist = trim(hist.concat([{ role: "user", content: user }, { role: "assistant", content: answer }]));
    full = full.concat([{ role: "user", content: user }, { role: "assistant", content: answer }]); if (full.length > MAXF) full = full.slice(full.length - MAXF);          /* CH8 */
    if (typeof window !== "undefined" && window.sxChat && window.sxChat.saved) window.sxChat.saved(full.slice());          /* CH8: save after a finished answer */
  }
  function setHist(msgs) { full = (msgs || []).filter(function (m) { return m && typeof m.content === "string" && (m.role === "user" || m.role === "assistant"); }).map(function (m) { return { role: m.role, content: m.content }; }).slice(-MAXF); hist = trim(full.slice()); }          /* CH8: an opened saved chat */
  function failWords(status, j) {
    if (j && j.error) return j.error;
    if (status === 401) return "Sign in again to use the chat.";
    if (status === 402) return "The chat is for paid plans.";
    return "The chat could not answer (" + status + "). Try again in a moment.";
  }

  function reply(text, files, onChunk) {
    text = String(text || "").trim();
    var has = !!(files && files.length);
    if (!text && !has) return Promise.resolve("Type your question first.");
    var asked = text || "Please look at what I attached and tell me what it says.";          /* CH6: an attachment alone is a question too */
    var msgs = trim(hist.concat([{ role: "user", content: asked }])), acc = "", err = "";
    return payload(has ? files : []).then(function (extra) {
      return window.SXA.token().then(function (t) {
        var h = { "Content-Type": "application/json" }; if (t) h.Authorization = "Bearer " + t;
        var body = { messages: msgs }; if (window.sxChat && window.sxChat.lang) body.lang = window.sxChat.lang(); if (window.sxChat && window.sxChat.mode) body.mode = window.sxChat.mode();          /* CH14 */ if (extra.docs) body.docs = extra.docs; if (extra.images) body.images = extra.images; if (extra.pdfs) body.pdfs = extra.pdfs;
        return fetch("/api/chat", { method: "POST", headers: h, body: JSON.stringify(body) });
      });
    }).then(function (res) {
      if (!res.ok) return res.json().catch(function () { return {}; }).then(function (j) { throw new Error(failWords(res.status, j)); });
      function take(events) { events.forEach(function (o) { if (typeof o.t === "string") { acc += o.t; if (onChunk) onChunk(o.t); } else if (typeof o.error === "string") err = o.error; else if (o.act && typeof o.act === "object" && window.sxChat && window.sxChat.card) window.sxChat.card(o.act);          /* CH7: a Confirm card */ }); }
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
      remember(asked, acc);                                         /* only a finished answer joins the conversation */
      if (err && onChunk) onChunk("\n\n" + err);
      return acc;
    });
  }

  var API = { parseSSE: parseSSE, reply: reply, payload: payload, H: H, LIM: LIM, history: function () { return hist.slice(); }, full: function () { return full.slice(); }, setHist: setHist, reset: function () { hist = []; full = []; }, MAXH: MAXH, MAXF: MAXF };
  if (typeof module !== "undefined" && module.exports) module.exports = API;
  if (typeof window !== "undefined" && window.sxChat && window.SXA) {
    window.sxChat.setReply(reply);
    window.sxChat.onReset = function () { hist = []; full = []; };
    window.sxChat.history = function () { return full.slice(); }; window.sxChat.setHist = setHist;          /* CH8 */
  }
})();

/* DB1: runs only inside the spaceXBot Windows app (pywebview). When this page makes a personal key (Connect tab > Make my key) the key is handed to the
   trading engine on this PC, so the person never copies or pastes it. Removing the link forgets it. In a normal browser or the Android app nothing here runs. */
(function () {
  "use strict";
  if (window.__sxbDesk) return; window.__sxbDesk = 1;
  var on = false;
  function api() { return window.pywebview && window.pywebview.api; }
  function toast(t) { if (window.sxToast) window.sxToast(t); }
  function hideDownload() { var s = document.createElement("style"); s.textContent = "#winapp{display:none!important}"; document.head.appendChild(s); }
  function send(fn, key) {
    var a = api(); if (!a || !a[fn]) return;
    var q; try { q = fn === "save_key" ? a.save_key(location.origin, key) : a.clear_key(); } catch (e) { return; }
    Promise.resolve(q).then(function (r) {
      if (r && r.ok) toast(fn === "save_key" ? "Connected to the desktop app. It trades while MetaTrader 5 is open." : "Desktop app disconnected.");
      else if (r && r.error) toast(r.error);
    }, function () {});
  }
  function wrap() {
    var f = window.fetch; if (!f) return;
    window.fetch = function (input, init) {
      var p = f.apply(this, arguments);
      try {
        var url = typeof input === "string" ? input : (input && input.url) || "", m = String((init && init.method) || (input && input.method) || "GET").toUpperCase();
        var path = url.replace(location.origin, "").split("?")[0];
        if (m === "POST" && path === "/api/link/key") p.then(function (r) { if (r && r.ok) r.clone().json().then(function (j) { if (j && typeof j.key === "string") send("save_key", j.key); }).catch(function () {}); }).catch(function () {});
        if (m === "DELETE" && path === "/api/link") p.then(function (r) { if (r && r.ok) send("clear_key"); }).catch(function () {});
      } catch (e) {}
      return p;
    };
  }
  function start() { if (on || !api()) return; on = true; hideDownload(); wrap(); }
  window.addEventListener("pywebviewready", start); start();
})();

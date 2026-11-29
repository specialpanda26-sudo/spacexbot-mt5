/* OR1: the Bot tab, organised. The tab had 20+ cards in one long scroll. This adds ONE category bar (Overview / Trading / Safety / Tools) at the top and shows only
   the cards of the chosen category. Nothing is moved, rewritten or removed: the cards stay where the other scripts put them, the others are only hidden with a class
   (orgx-off), so every card keeps working. "Find a setting" stays on top in every category, and a jump from Find or from the Bot status card to a card in another
   category opens that category first. A card this file cannot place is always shown (nothing can vanish). The pure part (classify) also loads in node, for tests/test_or1.py. */
(function (root) {
  "use strict";
  var CATS = [["status", "Overview"], ["trade", "Trading"], ["safe", "Safety"], ["tools", "Tools"]];
  var BYID = { botstatec: ["status"], livebar: ["status"], acctc: ["status"], screenc: ["tools"], sharec: ["tools"], streakc: ["safe"], posc: ["trade"], presetc: ["trade"], qpc: ["trade"], prefc: ["trade"] };
  var RULES = [
    ["tools", /find a setting|screen assistant|backtest|bot memory|share|friend|invite/],
    ["status", /bot status|^account|live|trade on|open trades|run check|autobot|platform/],
    ["trade", /group target|burst|cycle|strateg|lot size|small account|positions at once|take small|preset|mode/],
    ["safe", /limit|risk|safety|session|streak|pause|loss|news/]
  ];

  function byTitle(t) {                       /* one heading -> a category id, or null */
    t = String(t || "").toLowerCase().trim(); if (!t) return null;
    for (var i = 0; i < RULES.length; i++) if (RULES[i][1].test(t)) return RULES[i][0];
    return null;
  }
  function classify(id, titles, cls) {        /* -> list of category ids the card belongs to, or null = always show */
    if (/(^|\s)sxfind(\s|$)/.test(cls || "")) return null;            /* the search box stays on top everywhere */
    var out = [];
    (titles || []).forEach(function (t) { var c = byTitle(t); if (c && out.indexOf(c) < 0) out.push(c); });
    if (!out.length && id && BYID[id]) out = BYID[id].slice();
    return out.length ? out : null;
  }

  if (typeof document === "undefined") { if (typeof module !== "undefined" && module.exports) module.exports = { classify: classify, byTitle: byTitle, CATS: CATS }; return; }

  var vb = document.getElementById("view-bot"); if (!vb) return;
  var KEY = "sxb_orgcat", cur = "status", bar = null;
  try { var sv = localStorage.getItem(KEY); if (CATS.some(function (c) { return c[0] === sv; })) cur = sv; } catch (e) {}

  var S = document.createElement("style");
  S.textContent = "#view-bot>.orgx-off{display:none!important}.orgx{margin:0 0 12px}.orgx .seg{display:flex;width:100%}.orgx .seg button{flex:1;padding:8px 6px}";
  document.head.appendChild(S);

  function cardsOf() { return Array.prototype.filter.call(vb.children, function (c) { return c !== bar && c.nodeType === 1; }); }
  function catsOf(c) {
    var ts = Array.prototype.map.call(c.querySelectorAll("h2"), function (h) { return h.textContent; });
    return classify(c.id, ts, c.className);
  }
  function apply() {
    cardsOf().forEach(function (c) {
      var k = catsOf(c), off = !!k && k.indexOf(cur) < 0;
      if (c.classList.contains("orgx-off") !== off) c.classList.toggle("orgx-off", off);
    });
    if (bar) Array.prototype.forEach.call(bar.querySelectorAll("button"), function (b) { b.setAttribute("aria-pressed", String(b.dataset.c === cur)); });
  }
  function pick(id, save) {
    cur = id; if (save !== false) { try { localStorage.setItem(KEY, id); } catch (e) {} }
    apply();
  }
  function build() {
    bar = document.createElement("div"); bar.className = "orgx";
    var seg = document.createElement("div"); seg.className = "seg"; seg.setAttribute("role", "group"); seg.setAttribute("aria-label", "Bot settings sections");
    CATS.forEach(function (c) {
      var b = document.createElement("button"); b.type = "button"; b.dataset.c = c[0]; b.textContent = c[1];
      b.addEventListener("click", function () { pick(c[0]); try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch (e) {} });
      seg.appendChild(b);
    });
    bar.appendChild(seg);
  }
  function place() { if (vb.firstChild !== bar) vb.insertBefore(bar, vb.firstChild); }

  build(); place(); apply();
  var T = null, MO = new MutationObserver(function () { clearTimeout(T); T = setTimeout(function () { place(); apply(); }, 60); });
  MO.observe(vb, { childList: true, subtree: true, characterData: true });

  /* a jump (Find a setting, the Bot status card) to a card that is in another section opens that section first */
  var osi = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function () {
    try {
      var c = this; while (c && c.parentNode !== vb) c = c.parentNode;
      if (c && c.classList && c.classList.contains("orgx-off")) { var k = catsOf(c); if (k && k.length) pick(k[0], false); }
    } catch (e) {}
    return osi.apply(this, arguments);
  };
  window.sxOrg = { pick: pick, current: function () { return cur; }, apply: apply };
})(typeof window !== "undefined" ? window : this);

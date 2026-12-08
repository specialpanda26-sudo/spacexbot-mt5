/* OR1 + OR2: the long tabs, organised. Bot, Home, Connect and Profile each had many cards in one long scroll. This adds ONE section bar at the top of each of them
   (Bot: Overview / Trading / Safety / Tools; Home: Today / Learn / Plan; Connect: Connection / MT5 / Phone mode; Profile: You / Alerts / Security) and shows only the
   cards of the chosen section. Nothing is moved, rewritten or removed: the cards stay where the other scripts put them, the others are only hidden with a class
   (orgx-off), so every card keeps working. On the Bot tab "Find a setting" stays on top in every section, and a jump from Find or from the Bot status card to a card
   in another section opens that section first. A card this file cannot place is always shown (nothing can vanish). Market and Trades already have their own tabs.
   The pure part (classify) also loads in node, for tests/test_or1.py and tests/test_or2.py. */
(function (root) {
  "use strict";
  var CONFIG = {
    bot: { start: "status", cats: [["status", "Overview"], ["trade", "Trading"], ["safe", "Safety"], ["tools", "Tools"]], always: /(^|\s)sxfind(\s|$)/,
      byid: { botstatec: "status", livebar: "status", acctc: "status", screenc: "tools", sharec: "tools", streakc: "safe", posc: "trade", presetc: "trade", qpc: "trade", prefc: "trade" },
      rules: [["tools", /find a setting|screen assistant|backtest|bot memory|share|friend|invite/], ["status", /bot status|^account|live|trade on|open trades|run check|autobot|platform/],
              ["trade", /group target|burst|cycle|strateg|lot size|small account|positions at once|take small|preset|mode/], ["safe", /limit|risk|safety|session|streak|pause|loss|news/]] },
    home: { start: "today", cats: [["today", "Today"], ["learn", "Learn"], ["plan", "Plan"]], always: null,
      byid: { guidec: "learn", coursec: "learn", roadc: "learn", "buddy-card": "today", livec: "today", liveempty: "today", pnlc: "today", subCard: "plan", props: "plan" },
      rules: [["learn", /learn|guide|course|road/], ["today", /daily goals|safety checks|sign in to see|no account|live|profit and loss/], ["plan", /trade with the brokers|properties|plan|subscription/]] },
    connect: { start: "conn", cats: [["conn", "Connection"], ["mt5", "MT5"], ["phone", "Phone mode"]], always: null,
      byid: { whyc: "conn", mt5c: "mt5", eac: "mt5", phonec: "phone", runningc: "phone" },
      rules: [["phone", /phone mode|running/], ["mt5", /mt5|expert|bridge|windows app/], ["conn", /platforms|your broker|how it connects|where the analysis|connection/]] },
    profile: { start: "you", cats: [["you", "You"], ["alerts", "Alerts"], ["sec", "Security"]], always: /pf-hero|pf-empty/,
      byid: {},
      rules: [["you", /personal details|trading profile/], ["alerts", /notification/], ["sec", /security|privacy|account/]] }
  };

  function byTitle(cfg, t) {                  /* one heading -> a section id, or null */
    t = String(t || "").toLowerCase().trim(); if (!t) return null;
    for (var i = 0; i < cfg.rules.length; i++) if (cfg.rules[i][1].test(t)) return cfg.rules[i][0];
    return null;
  }
  function classify(name, id, titles, cls) {  /* -> list of section ids the card belongs to, or null = always show */
    var cfg = CONFIG[name]; if (!cfg) return null;
    if (cfg.always && cfg.always.test(cls || "")) return null;
    var out = [];
    (titles || []).forEach(function (t) { var c = byTitle(cfg, t); if (c && out.indexOf(c) < 0) out.push(c); });
    if (!out.length) {
      if (id && cfg.byid[id]) out = [cfg.byid[id]];
      else String(cls || "").split(/\s+/).forEach(function (k) { if (k && !out.length && Object.prototype.hasOwnProperty.call(cfg.byid, k)) out = [cfg.byid[k]]; });
    }
    return out.length ? out : null;
  }

  if (typeof document === "undefined") { if (typeof module !== "undefined" && module.exports) module.exports = { classify: classify, byTitle: byTitle, CONFIG: CONFIG, CATS: CONFIG.bot.cats }; return; }

  var S = document.createElement("style");
  S.textContent = ".view>.orgx-off{display:none!important}.orgx{margin:0 0 12px}.orgx .seg{display:flex;width:100%}.orgx .seg button{flex:1;padding:8px 6px}";
  document.head.appendChild(S);

  var PAGES = {};
  function manage(name) {
    var cfg = CONFIG[name], vb = document.getElementById("view-" + name); if (!vb) return;
    var KEY = name === "bot" ? "sxb_orgcat" : "sxb_org_" + name, cur = cfg.start, bar = null;
    try { var sv = localStorage.getItem(KEY); if (cfg.cats.some(function (c) { return c[0] === sv; })) cur = sv; } catch (e) {}

    function cardsOf() { return Array.prototype.filter.call(vb.children, function (c) { return c !== bar && c.nodeType === 1; }); }
    function catsOf(c) {
      var ts = Array.prototype.map.call(c.querySelectorAll("h2"), function (h) { return h.textContent; });
      return classify(name, c.id, ts, c.className);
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
    bar = document.createElement("div"); bar.className = "orgx";
    var seg = document.createElement("div"); seg.className = "seg"; seg.setAttribute("role", "group"); seg.setAttribute("aria-label", "Sections");
    cfg.cats.forEach(function (c) {
      var b = document.createElement("button"); b.type = "button"; b.dataset.c = c[0]; b.textContent = c[1];
      b.addEventListener("click", function () { pick(c[0]); try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch (e) {} });
      seg.appendChild(b);
    });
    bar.appendChild(seg);
    function place() { if (vb.firstChild !== bar) vb.insertBefore(bar, vb.firstChild); }
    place(); apply();
    var T = null, MO = new MutationObserver(function () { clearTimeout(T); T = setTimeout(function () { place(); apply(); }, 60); });
    MO.observe(vb, { childList: true, subtree: true, characterData: true });
    PAGES[name] = { vb: vb, pick: pick, current: function () { return cur; }, apply: apply, catsOf: catsOf };
  }
  Object.keys(CONFIG).forEach(manage);

  /* a jump (Find a setting, the Bot status card) to a card that is in another section opens that section first */
  var osi = Element.prototype.scrollIntoView;
  Element.prototype.scrollIntoView = function () {
    try {
      Object.keys(PAGES).forEach(function (n) {
        var P = PAGES[n], c = this; if (!P.vb.contains(c)) return;
        while (c && c.parentNode !== P.vb) c = c.parentNode;
        if (c && c.classList && c.classList.contains("orgx-off")) { var k = P.catsOf(c); if (k && k.length) P.pick(k[0], false); }
      }, this);
    } catch (e) {}
    return osi.apply(this, arguments);
  };
  window.sxOrg = PAGES;
})(typeof window !== "undefined" ? window : this);

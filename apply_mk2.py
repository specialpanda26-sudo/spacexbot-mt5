"""Section MK2 (markets picker card on the Admin page). Run from the project folder: python apply_mk2.py  (safe to run twice). Needs MK1 first."""
def edit(path, pairs):
    s = open(path, encoding='utf-8').read(); o = s
    for old, new in pairs:
        if new in s: continue
        assert s.count(old) == 1, path + ': text not found exactly once: ' + old[:60]
        s = s.replace(old, new, 1)
    if s != o: open(path, 'w', encoding='utf-8').write(s)
    print('ok', path)

CARD = ("'<h3 style=\"margin:8px 0 0\">Markets</h3><p class=\"note\">Tick the markets the bot should trade, then press Save. Bitcoin, Ethereum and the other coins never close, so the bot also trades them on Saturday and Sunday while gold and forex rest. Your broker must offer the market, and on MT5 the same names must be in the EA Symbols input. Up to 8. The strategies were built for gold: try coins on a demo account first.</p>"
        "<div id=\"mkList\" style=\"display:flex;flex-wrap:wrap;gap:8px\"></div>"
        "<label class=\"note\" style=\"display:flex;gap:8px;align-items:center\"><input type=\"checkbox\" id=\"mkWk\" checked> Coins only on weekends (Friday 20:00 UTC to Sunday night)</label>"
        "<div style=\"display:flex;gap:8px;flex-wrap:wrap\"><button class=\"btn primary\" id=\"mkSave\">Save markets</button></div><p class=\"note\" id=\"mkMsg\" role=\"status\"></p>'+\n ")
JS = r'''/*MK1-start*/
 function mkShow(s){var h=s.markets.map(function(m){return{sym:m.sym,name:m.name,on:m.on,wk:m.weekend}}).concat((s.custom||[]).map(function(x){return{sym:x,name:"Your own market",on:true,wk:false}})).map(function(m){return'<label class="note" style="display:flex;gap:6px;align-items:center;border:1px solid var(--line,#8884);border-radius:10px;padding:6px 10px"><input type="checkbox" data-mk="'+esc(m.sym)+'"'+(m.on?" checked":"")+'> '+esc(m.name)+' <span class="muted">'+esc(m.sym)+(m.wk?" · weekends too":"")+'</span></label>'}).join("");
  $("#mkList").innerHTML=h;$("#mkWk").checked=s.crypto_on?s.mode==="weekend":true;
  var t=["Trading now: "+s.symbols+"."];t.push(s.crypto_on?"Coins are on ("+(s.mode==="weekend"?"weekends only":"every day")+"). Gold and forex rest on weekends.":"No coin is ticked: the bot rests on Saturday and Sunday. Tick Bitcoin or Ethereum to trade on weekends.");$("#mkMsg").textContent=t.join(" ")}
 $("#mkSave").onclick=function(){var b=this,m=$("#mkMsg"),l=$$("[data-mk]",ovEl).filter(function(x){return x.checked}).map(function(x){return x.dataset.mk});
  if(!l.length)return tst("Tick at least one market");if(l.length>8)return tst("Pick at most 8 markets");
  b.disabled=true;m.textContent="Saving...";SXA.api("/api/admin/markets",{method:"POST",body:{symbols:l,weekend_only:$("#mkWk").checked}}).then(function(r){mkShow(r);tst("Markets saved")}).catch(function(e){m.textContent=e.message||"Not saved"}).then(function(){b.disabled=false})};
 SXA.api("/api/admin/markets").then(mkShow).catch(function(){});
 /*MK1-end*/
'''
edit('static/index.html', [
 (" '<h3 style=\"margin:8px 0 0\">Bitcoin on weekends</h3>", " " + CARD + "'<h3 style=\"margin:8px 0 0\">Bitcoin on weekends</h3>"),
 ("/*B1-start*/\n function btShow", JS + "/*B1-start*/\n function btShow"),
])

NOTE = """
## Section MK1 + MK2 (markets picker: Bitcoin, Ethereum and more on weekends) DONE (Nov 29)
- Owner wish (dictated): the bot did not run on weekends and he could not find the setting; he wants a place to change the market (BTCUSD, ETHUSD...) and trade the ones that run on weekends.
- Cause: only BTCUSD counted as a weekend market (risk.CRYPTO). With Symbols = gold and forex the gate said 'weekend/Friday-night risk' and the app message said 'not a setting you can change'.
- MK1 (server): risk.CRYPTO now BTC, ETH, LTC, XRP, SOL, BNB, DOGE, ADA, BCH (prefix match); risk.crypto_base(); backend/markets.py (catalog, status, set_symbols: 1 to 8 markets, crypto turns crypto_weekend on, weekend_only sets btc_mode);
  GET/POST /api/admin/markets (admin only); assist.crypto_contract(): Bitcoin keeps btc_contract, other coins use setting contract_<SYMBOL> (e.g. contract_ETHUSD) else 1 coin per lot; feed.DEFAULT_MAP + parse_map add the crypto Yahoo names even when a Render FEED_MAP exists;
  btc_switch only touches Bitcoin now (switch off keeps Ethereum); botstate weekend message points to Admin > Markets. Old tests test_ds1, test_wknd9, test_feed2 updated (ETH is crypto now). Tests: tests/test_mk1.py.
- MK2 (page): Admin panel card 'Markets' (tick boxes, 'Coins only on weekends', Save). Tests: tests/test_mk2.py (node).
- NOT changed: the MT5 EA only sends candles for the markets in ITS OWN Symbols input, so BTCUSD and ETHUSD must also be typed there (and the broker must offer them). Lot size for ETH and others is a guess (1 coin per lot) until contract_<SYMBOL> is set from MT5 Specification > Contract size.
- Known old failures on a weekend date, not from this change: test_btc1 (route text), test_wknd9 (daily loss), test_cy2, test_n4, test_n5, test_all gate checks.
"""
h = open('docs/HANDOFF.md', encoding='utf-8').read()
if 'Section MK1 + MK2' not in h:
    open('docs/HANDOFF.md', 'a', encoding='utf-8').write(NOTE); print('ok docs/HANDOFF.md')

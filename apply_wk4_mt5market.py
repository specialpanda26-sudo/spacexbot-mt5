import sys
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    if new in s: print('already done:', path, old[:40].strip()); return
    if old not in s: sys.exit('NOT FOUND in %s: %s' % (path, old[:70]))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1)); print('patched', path)
H = 'static/index.html'
# WK4: a screen for the MT5 market switch (the API /api/markets existed, the screen did not)
sub(H, " '<div id=\"tlab\"></div>'+",
''' '<h3 style="margin:8px 0 0">MT5 bot: which market</h3><p class="note">Which market the MT5 bot trades. This is separate from the Markets list above (that one is for Deriv and Binance). The market must also be in the EA Symbols input on your PC, and use the broker name (for example ETHUSD).</p><p class="note" id="mtList" role="status"></p><div class="field"><input class="inp" id="mtSym" type="text" maxlength="12" autocapitalize="characters" placeholder="ETHUSD"></div><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn primary" id="mtOnly">Trade only this</button><button class="btn" id="mtAdd">Add this</button><button class="btn" id="mtAll">All markets</button></div><p class="note" id="mtMsg" role="status"></p>'+
 '<div id="tlab"></div>'+''')
js = ''' function mtShow(s){var h=[];h.push(s.all?"Trading: every market the EA sends.":"Trading only: "+(s.chosen||[]).join(", ")+".");(s.markets||[]).forEach(function(m){h.push(m.sym+(m.sent_by_ea?" (EA sends it)":" (EA is NOT sending it)")+(m.note?" - "+m.note:""))});if(!s.ea_known)h.push("The EA has not reported its markets yet.");$("#mtList").textContent=h.join("  |  ")}
 function mtCall(body,b){b.disabled=true;$("#mtMsg").textContent="Working...";return SXA.api("/api/markets",{method:"POST",body:body}).then(function(r){mtShow(r);$("#mtMsg").textContent="Saved";tst("MT5 market saved")}).catch(function(e){$("#mtMsg").textContent=e.message||"Not saved"}).then(function(){b.disabled=false})}
 $("#mtOnly").onclick=function(){mtCall({to:$("#mtSym").value,mode:"only"},this)};
 $("#mtAdd").onclick=function(){mtCall({to:$("#mtSym").value,mode:"add"},this)};
 $("#mtAll").onclick=function(){mtCall({mode:"all"},this)};
 SXA.api("/api/markets").then(mtShow).catch(function(){});
'''
s = open(H, encoding='utf-8').read()
anchor = '/*WK1-end*/\n' if '/*WK1-end*/\n' in s else ' /*B1-end*/\n'
sub(H, anchor, anchor + '/*WK4-start*/\n' + js + '/*WK4-end*/\n')

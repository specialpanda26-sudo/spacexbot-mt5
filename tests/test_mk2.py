"""Section MK2 checks: the Markets card on the Admin page. Needs node. Run: python tests/test_mk2.py"""
import os, re, sys, json, subprocess, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..')
HTML = open(os.path.join(ROOT, 'static', 'index.html'), encoding='utf-8').read()
R = []
def T(n, ok): R.append((n, bool(ok))); print('PASS' if ok else 'FAIL', n)
T('card is on the admin panel, before the Bitcoin card', 0 < HTML.index('id="mkList"') < HTML.index('Bitcoin on weekends</h3>') and 'id="mkSave"' in HTML and 'id="mkWk"' in HTML and 'id="mkMsg"' in HTML)
T('card text says what to do and the limits', 'Tick the markets' in HTML and 'Up to 8' in HTML and 'EA Symbols input' in HTML)
T('markers appear once', HTML.count('/*MK1-start*/') == 1 and HTML.count('/*MK1-end*/') == 1)
blk = HTML[HTML.index('/*MK1-start*/'):HTML.index('/*MK1-end*/')]
T('it calls the right endpoint and sends symbols and weekend_only', blk.count('/api/admin/markets') == 2 and 'symbols:l' in blk and 'weekend_only:' in blk)
T('every value shown goes through esc()', 'esc(m.sym)' in blk and 'esc(m.name)' in blk and 'esc(s.symbols' not in blk)
scripts = re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', HTML, re.S)
mine = [x for x in scripts if '/*MK1-start*/' in x]
T('the page script that holds the card is found', len(mine) == 1)
tf = os.path.join(HERE, 'mk2_syntax.js'); open(tf, 'w', encoding='utf-8').write(mine[0] if mine else '')
try: T('that whole page script has no syntax error (node --check)', subprocess.run(['node', '--check', tf], capture_output=True, text=True, timeout=30).returncode == 0)
finally: os.remove(tf)
harness = r'''
var out=[],calls=[],els={};
function el(){return{textContent:"",innerHTML:"",checked:false,disabled:false}}
["#mkList","#mkWk","#mkMsg","#mkSave"].forEach(function(k){els[k]=el()});
function $(k){return els[k]}
var boxes=[];function $$(){return boxes}
var ovEl={};var toasts=[];function tst(t){toasts.push(t)}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
var SXA={api:function(u,o){calls.push([u,o&&o.body]);return Promise.resolve(RESP)}};
var RESP={markets:[{sym:"XAUUSD",name:"Gold",kind:"metal",on:true,weekend:false},{sym:"ETHUSD",name:"Ethereum",kind:"crypto",on:false,weekend:true}],custom:["MYX"],symbols:"XAUUSD,MYX",max:8,crypto_on:false,mode:"always",weekend_now:true};
''' + blk + r'''
setTimeout(function(){
 var html=els["#mkList"].innerHTML;
 out.push(["list shows both markets and the custom one",html.indexOf('data-mk="XAUUSD" checked')>0&&html.indexOf('data-mk="ETHUSD"')>0&&html.indexOf('ETHUSD" checked')<0&&html.indexOf('data-mk="MYX" checked')>0]);
 out.push(["coin shows weekends too",html.indexOf("weekends too")>0]);
 out.push(["no coin: message tells to tick Bitcoin or Ethereum and the box defaults to weekends only",els["#mkMsg"].textContent.indexOf("Tick Bitcoin or Ethereum")>0&&els["#mkWk"].checked===true]);
 boxes=[{checked:true,dataset:{mk:"XAUUSD"}},{checked:true,dataset:{mk:"ETHUSD"}},{checked:false,dataset:{mk:"MYX"}}];
 RESP={markets:[],custom:[],symbols:"XAUUSD,ETHUSD",max:8,crypto_on:true,mode:"weekend"};
 els["#mkWk"].checked=true;els["#mkSave"].onclick.call(els["#mkSave"]);
 setTimeout(function(){
  var c=calls[calls.length-1];
  out.push(["save sends only the ticked markets and the weekend box",c[0]==="/api/admin/markets"&&JSON.stringify(c[1].symbols)==='["XAUUSD","ETHUSD"]'&&c[1].weekend_only===true]);
  out.push(["after save: toast and message",toasts.indexOf("Markets saved")>=0&&els["#mkMsg"].textContent.indexOf("weekends only")>0&&els["#mkSave"].disabled===false]);
  var n=calls.length;boxes=[{checked:false,dataset:{mk:"XAUUSD"}}];els["#mkSave"].onclick.call(els["#mkSave"]);
  out.push(["nothing ticked: no request, a toast",calls.length===n&&toasts.indexOf("Tick at least one market")>=0]);
  boxes=[];for(var i=0;i<9;i++)boxes.push({checked:true,dataset:{mk:"M"+i+"_USD"}});els["#mkSave"].onclick.call(els["#mkSave"]);
  out.push(["more than 8: no request, a toast",calls.length===n&&toasts.indexOf("Pick at most 8 markets")>=0]);
  console.log(JSON.stringify(out));
 },20);
},20);
'''
p = os.path.join(HERE, 'mk2_harness.js'); open(p, 'w', encoding='utf-8').write(harness)
try:
    r = subprocess.run(['node', p], capture_output=True, text=True, timeout=30)
    try: res = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: res = []; print(r.stdout, r.stderr)
    for n, ok in res: T(n, ok)
    T('the harness ran all 7 browser checks', len(res) == 7)
finally:
    os.remove(p)
print('\n%d/%d passed' % (sum(1 for _, o in R if o), len(R))); sys.exit(0 if all(o for _, o in R) else 1)

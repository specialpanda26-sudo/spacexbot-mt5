"""Footer download button: on a Windows PC it offers the Windows app, not the Android one. Run from the repo root: python3 apply_s3b_footer.py"""
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    assert s.count(old) == 1, (path, old[:60], s.count(old))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))

EXE = 'https://github.com/specialpanda26-sudo/spacexbot-mt5/releases/download/desktop-latest/spacexbot-desktop.exe'
sub('static/index.html', 'var a=document.getElementById("apkDl");if(a)a.hidden=false',
    'var a=document.getElementById("apkDl");if(a){if(/Windows NT/.test(navigator.userAgent)&&!/Android/.test(navigator.userAgent)){a.href="' + EXE + '";a.lastChild.nodeValue="Download Windows app"}a.hidden=false}')

sub('tests/test_exe.py', "@T('connect tab: link points at the same file name the workflow builds')",
"""@T('footer button: a Windows PC gets the Windows app, a phone or other computer keeps the Android one, the Android app sees none')
def _():
    h = read('static', 'index.html'); i = h.index('var a=document.getElementById("apkDl")'); s = h[h.rindex('<script>', 0, i) + 8:h.index('</script>', i)]
    assert 'desktop-latest/spacexbot-desktop.exe' in s and 'Download Windows app' in s
    n = shutil.which('node')
    if not n: return
    drv = ("function run(ua, cap){var a={hidden:true,href:'APK',lastChild:{nodeValue:'Download Android app'}};"
           "(function(window,navigator,document){" + s + "})({Capacitor:cap},{userAgent:ua},{getElementById:function(){return a}});"
           "return a.hidden+'|'+a.href.split('/').pop()+'|'+a.lastChild.nodeValue}"
           "var W='Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120';"
           "console.log([run(W),run('Mozilla/5.0 (Linux; Android 14; Pixel) Chrome/120 Mobile'),run('Mozilla/5.0 (Macintosh; Intel Mac OS X)'),run('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0)'),run(W,{isNativePlatform:function(){return true}})].join('\\\\n'))")
    f = os.path.join(HOME, 'foot.js'); open(f, 'w').write(drv)
    r = subprocess.run([n, f], capture_output=True, text=True); o = r.stdout.strip().split('\\n')
    assert o == ['false|spacexbot-desktop.exe|Download Windows app', 'false|APK|Download Android app', 'false|APK|Download Android app', 'true|APK|Download Android app', 'true|APK|Download Android app'], (o, r.stderr[:200])

@T('connect tab: link points at the same file name the workflow builds')""")
print('applied: footer download button follows the device')

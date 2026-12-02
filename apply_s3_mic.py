"""S3 + mic: pywebview in the Windows build, its self-test and build-log check; Android microphone permission. Run from the repo root: python3 apply_s3_mic.py"""
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    assert s.count(old) == 1, (path, old[:60], s.count(old))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new))

# 1. requirements
sub('desktop/requirements.txt', 'MetaTrader5>=5.0.45; sys_platform == "win32"', 'MetaTrader5>=5.0.45; sys_platform == "win32"\npywebview>=5.3; sys_platform == "win32"')

# 2. launcher self-test
sub('desktop_app.py', "CHECKS = ('tkinter', 'requests', 'MetaTrader5',", "CHECKS = ('tkinter', 'requests', 'MetaTrader5', 'webview',")
sub('desktop_app.py', "    try:\n        import tkinter\n        r = tkinter.Tk()",
"""    if sys.platform == 'win32':          # the parts pywebview needs to show a page in a Windows window (Edge WebView2 through pythonnet)
        for name in WIN_CHECKS:
            try: __import__(name); out.append('ok   ' + name)
            except Exception as e: ok = False; out.append('FAIL %s: %s: %s' % (name, e.__class__.__name__, e))
    try:
        import tkinter
        r = tkinter.Tk()""")
sub('desktop_app.py', "\ndef selftest(path):", "WIN_CHECKS = ('clr', 'webview.platforms.edgechromium')\n\ndef selftest(path):")

# 3. workflow
w = '.github/workflows/desktop.yml'
sub(w, "          python -m pip list\n", "          mkdir -p logs\n          python -m pip list | tee logs/pip-list.txt\n")
sub(w, "        run: python tests/test_gui.py\n", "        run: |\n          python tests/test_gui.py\n          python tests/test_webwin.py\n")
sub(w, "--collect-all MetaTrader5 --hidden-import numpy", "--collect-all MetaTrader5 --collect-all webview --collect-all pythonnet --collect-all clr_loader --hidden-import clr --hidden-import numpy")
sub(w, "--hidden-import desktop.engine --hidden-import desktop.presenter --hidden-import desktop.gui \\\n",
       "--hidden-import desktop.engine --hidden-import desktop.presenter --hidden-import desktop.gui --hidden-import desktop.webwin \\\n")
sub(w, "      - name: Self-test the finished exe",
"""      - name: Check the build logs (is the web window really inside?)
        run: |
          cp build/spacexbot-desktop/warn-spacexbot-desktop.txt logs/pyinstaller-warnings.txt 2>/dev/null || echo "no warnings file"
          if grep -E "^[0-9]+ ERROR:|Hidden import '(desktop|webview|clr)[^']*' not found" logs/pyinstaller.txt; then echo "the build log reports a missing part (lines above)"; exit 1; fi
          grep -qi "webview" logs/pyinstaller.txt || { echo "pywebview does not appear in the build log: it was not collected"; exit 1; }
          echo "build log looks clean"

      - name: Self-test the finished exe""")

# 4. desktop tests
sub('tests/test_webwin.py', "assert sorted(pub) == ['start', 'status', 'stop'], pub", "assert sorted(pub) == ['clear_key', 'save_key', 'start', 'status', 'stop'], pub")
sub('tests/test_webwin.py', "@T('the page can only call status, start and stop (the runner is hidden)')", "@T('the page can only call status, start, stop, save_key and clear_key (the runner is hidden)')")
sub('tests/test_exe.py', "    m['MetaTrader5'] = types.ModuleType('MetaTrader5') if mt else None\n", "    m['MetaTrader5'] = types.ModuleType('MetaTrader5') if mt else None\n    m['webview'] = types.ModuleType('webview') if wv else None\n")
sub('tests/test_exe.py', "def stand_ins(tk=True, mt=True):", "def stand_ins(tk=True, mt=True, wv=True):")
sub('tests/test_exe.py', "@T('selftest: no usable window system",
"""@T('selftest: pywebview missing -> names it, FAIL, exit 1')
def _():
    p = os.path.join(HOME, 'st2b.txt')
    with stand_ins(wv=False): rc = desktop_app.selftest(p)
    t = open(p).read(); assert rc == 1 and 'FAIL webview' in t and 'SELFTEST FAIL' in t, t

@T('selftest: on Windows the pythonnet and Edge parts are checked too')
def _():
    p = os.path.join(HOME, 'st2c.txt'); fake = {n: types.ModuleType(n) for n in ('clr', 'webview.platforms', 'webview.platforms.edgechromium')}
    with stand_ins(), mock.patch.dict(sys.modules, fake), mock.patch.object(desktop_app.sys, 'platform', 'win32'): rc = desktop_app.selftest(p)
    t = open(p).read(); assert rc == 0 and 'ok   clr' in t and 'ok   webview.platforms.edgechromium' in t, t
    with stand_ins(), mock.patch.dict(sys.modules, dict(fake, clr=None)), mock.patch.object(desktop_app.sys, 'platform', 'win32'): rc = desktop_app.selftest(p)
    assert rc == 1 and 'FAIL clr' in open(p).read()

@T('selftest: no usable window system""")
sub('tests/test_exe.py', "@T('workflow: the Android release",
"""@T('workflow: pywebview is installed, collected and listed; the build log is checked')
def _():
    w = read('.github', 'workflows', 'desktop.yml'); r = read('desktop', 'requirements.txt')
    assert re.search(r'^pywebview', r, re.M)
    for need in ('--collect-all webview', '--collect-all pythonnet', '--collect-all clr_loader', '--hidden-import clr', '--hidden-import desktop.webwin',
                 'logs/pyinstaller.txt', 'logs/pip-list.txt', 'Check the build logs', 'if: always()', 'tests/test_webwin.py'): assert need in w, need
    assert w.index('Check the build logs') < w.index('Self-test the finished exe')
    assert "'webview'" in read('desktop_app.py')

@T('workflow: the log check really catches a missing part and passes a clean log')
def _():
    w = read('.github', 'workflows', 'desktop.yml'); i = w.index('Check the build logs'); body = w[w.index('run: |', i) + 6:w.index('- name:', i)]
    body = '\\n'.join(l[10:] for l in body.splitlines()); b = shutil.which('bash')
    if not b: return
    def run(log, warn=True):
        d = tempfile.mkdtemp(dir=HOME); os.makedirs(os.path.join(d, 'logs'))
        open(os.path.join(d, 'logs', 'pyinstaller.txt'), 'w').write(log)
        return subprocess.run([b, '-c', body], cwd=d, capture_output=True, text=True).returncode
    assert run('123 INFO: Collecting webview\\n') == 0
    assert run('123 INFO: nothing here\\n') == 1
    assert run('9 ERROR: boom\\n1 INFO: webview\\n') == 1
    assert run("5 WARNING: Hidden import 'desktop.webwin' not found\\n1 INFO: webview\\n") == 1

@T('workflow: the Android release""")

# 5. Android microphone permission + clearer message inside the app
sub('android-wrapper/prepare.py', "for n in ('INTERNET', 'ACCESS_NETWORK_STATE'):", "for n in ('INTERNET', 'ACCESS_NETWORK_STATE', 'RECORD_AUDIO', 'MODIFY_AUDIO_SETTINGS'):          # the last two: without RECORD_AUDIO in the manifest Android never even asks, so the page always hears \"blocked\"")
js = 'static/chat_voice.js'
sub(js, 'if (c === "not-allowed" || c === "service-not-allowed") return fail("The microphone is blocked. Allow it for this site in your browser or phone settings, then try again.");',
        'if (c === "not-allowed" || c === "service-not-allowed") return fail(env.app ? "The microphone is blocked. Open your phone Settings > Apps > spaceXBot > Permissions, allow Microphone, then try again." : "The microphone is blocked. Allow it for this site in your browser or phone settings, then try again.");')
sub(js, 'Rec: Rec, android: /Android/i.test(navigator.userAgent || ""),', 'Rec: Rec, android: /Android/i.test(navigator.userAgent || ""), app: !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform()),')
sub('tests/test_ch9.py', "T('chat_voice.js is loaded ONCE",
"""T('Android build declares the microphone permission (without it the app can only say "blocked")', all(x in open(os.path.join(R, 'android-wrapper', 'prepare.py'), encoding='utf-8').read() for x in ("'RECORD_AUDIO'", "'MODIFY_AUDIO_SETTINGS'")))
T('inside the Android app the blocked message points to phone Settings > Apps > spaceXBot', 'Settings > Apps > spaceXBot' in src and 'env.app' in src)
T('chat_voice.js is loaded ONCE""")
print('applied: S3 pywebview build + microphone permission')

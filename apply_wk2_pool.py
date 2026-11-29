import sys
def sub(path, old, new):
    s = open(path, encoding='utf-8').read()
    if new in s: print('already done:', path, old[:40].strip()); return
    if old not in s: sys.exit('NOT FOUND in %s: %s' % (path, old[:70]))
    open(path, 'w', encoding='utf-8').write(s.replace(old, new, 1)); print('patched', path)
# WK2: when every database connection is busy, wait up to 10 seconds for a free one instead of failing with PoolError
sub('backend/store.py', "    p = _pg(); c = p.getconn()\n    try: yield c",
'''    p = _pg(); c = None
    for i in range(100):          # WK2: all connections busy -> wait (up to ~10 s) instead of failing with PoolError
        try: c = p.getconn(); break
        except Exception as e:
            if type(e).__name__ != 'PoolError' or i == 99: raise
            time.sleep(0.1)
    try: yield c''')

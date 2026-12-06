/* The bridge's connection to the signal server (PM5). Four calls, nothing else. The secret key goes only in the X-WA-Key header; it is never put in a URL,
   a log line or an error message. Errors say only what kind of problem it was (HTTP 401, timeout, network). */
export function cleanBase(url) {
  const s = String(url || '').trim().replace(/\/+$/, '');
  let u; try { u = new URL(s); } catch { return ''; }
  const local = u.hostname === 'localhost' || u.hostname === '127.0.0.1';
  if (u.protocol === 'https:' || (u.protocol === 'http:' && local)) return u.origin + (u.pathname === '/' ? '' : u.pathname.replace(/\/+$/, ''));
  return '';
}

export function makeApi({ base, key, fetchImpl = globalThis.fetch, timeoutMs = 15000 }) {
  const root = cleanBase(base);
  if (!root) throw new Error('SERVER_URL must start with https:// (or be http://localhost).');
  if (!key || typeof key !== 'string') throw new Error('WA_BRIDGE_KEY is missing.');
  async function call(method, path, body) {
    const ctl = new AbortController(); const timer = setTimeout(() => ctl.abort(), timeoutMs);
    let res;
    try {
      res = await fetchImpl(root + path, { method, headers: { 'X-WA-Key': key, 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body), signal: ctl.signal });
    } catch (e) { throw new Error(e && e.name === 'AbortError' ? 'timeout' : 'network'); }
    finally { clearTimeout(timer); }
    if (!res.ok) throw new Error('HTTP ' + res.status);
    try { return await res.json(); } catch { throw new Error('bad answer'); }
  }
  return {
    groups: list => call('POST', '/api/wa/groups', { groups: list }),
    command: ({ jid, text }) => call('POST', '/api/wa/command', { jid, text, from_me: true }),
    outbox: limit => call('GET', '/api/wa/outbox?limit=' + encodeURIComponent(String(limit))),
    ack: (id, ok, err) => call('POST', '/api/wa/ack', { id, ok: ok === true, err: ok === true ? undefined : String(err || 'not sent').slice(0, 120) })
  };
}

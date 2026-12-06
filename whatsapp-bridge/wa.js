/* The only file that talks to WhatsApp (PM5). It uses the Baileys library (an UNOFFICIAL WhatsApp Web client) and logs in as a LINKED DEVICE of the bot's own number:
   the first time a QR code is shown, you scan it in WhatsApp > Linked devices. The login is kept in the auth folder (never commit it: it is in .gitignore).
   It reports: connected, disconnected, the QR code, a message someone typed in a chat, and "the groups changed". It can: send a text, list the groups.
   It does not read, keep or forward any chat except through onMessage (the core only looks at messages YOU typed from the bot number). Nothing here is tested against real WhatsApp by the automatic tests. */
export async function connectWhatsApp({ authDir, pairNumber, onOpen, onClose, onMessage, onQr, onCode, onGroups, onLoggedOut, log = () => {} }) {
  const B = await import('@whiskeysockets/baileys');
  const pino = (await import('pino')).default;
  const makeWASocket = B.makeWASocket || B.default;
  const { state, saveCreds } = await B.useMultiFileAuthState(authDir);
  let version; try { version = (await B.fetchLatestBaileysVersion()).version; } catch { version = undefined; }
  let sock = null, stopped = false, retry = 0, timer = null, asked = false;

  function open() {
    sock = makeWASocket({ auth: state, version, logger: pino({ level: 'silent' }), browser: B.Browsers.ubuntu('Signals Bridge'), printQRInTerminal: false, syncFullHistory: false, markOnlineOnConnect: false });
    sock.ev.on('creds.update', saveCreds);
    sock.ev.on('connection.update', u => {
      if (u.qr) {
        if (pairNumber && /^[0-9]{8,15}$/.test(pairNumber)) {          // link with a phone number (when the bot's WhatsApp is on THIS phone and a QR code cannot be scanned)
          if (!asked && !state.creds.registered) { asked = true; sock.requestPairingCode(pairNumber).then(c => onCode && onCode(c), e => { asked = false; log('could not get a pairing code: ' + ((e && e.message) || 'error').slice(0, 80)); }); }
        } else if (onQr) onQr(u.qr);
      }
      if (u.connection === 'open') { retry = 0; onOpen(); }
      if (u.connection === 'close') {
        onClose();
        const code = u.lastDisconnect && u.lastDisconnect.error && u.lastDisconnect.error.output && u.lastDisconnect.error.output.statusCode;
        if (code === B.DisconnectReason.loggedOut) { stopped = true; if (onLoggedOut) onLoggedOut(); return; }
        if (stopped) return;
        retry++; const wait = Math.min(60000, 3000 * Math.pow(2, Math.min(retry, 5)));
        log('disconnected (code ' + code + '), trying again in ' + Math.round(wait / 1000) + 's');
        timer = setTimeout(open, wait);
      }
    });
    sock.ev.on('messages.upsert', ({ messages, type }) => {
      if (type !== 'notify' && type !== 'append') return;             // a message typed on the phone arrives as one of these; the core ignores anything older than a minute (history), and anything that is not from this number
      for (const m of messages || []) {
        const k = m && m.key; if (!k) continue;
        onMessage({ id: k.id, jid: k.remoteJid, fromMe: !!k.fromMe, ts: Number(m.messageTimestamp) || 0, message: m });
      }
    });
    for (const ev of ['groups.upsert', 'groups.update', 'group-participants.update']) sock.ev.on(ev, () => { if (onGroups) onGroups(); });
  }
  open();
  return {
    send: (jid, text) => { if (!sock) throw new Error('not connected'); return sock.sendMessage(jid, { text }); },
    groups: async () => Object.values(await sock.groupFetchAllParticipating()).map(g => ({ jid: g.id, name: g.subject, size: (g.participants || []).length })),
    stop: () => { stopped = true; if (timer) clearTimeout(timer); try { sock && sock.end(undefined); } catch { /* already closed */ } }
  };
}

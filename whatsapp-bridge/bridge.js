/* Start the bridge:  SERVER_URL=https://your-app.onrender.com WA_BRIDGE_KEY=the-same-secret node bridge.js
   (see README.md). It prints a QR code the first time. Nothing but short status lines is printed: never the key, never a message from a chat. */
import { makeApi, cleanBase } from './api.js';
import { makeBridge, textOf } from './core.js';
import { connectWhatsApp } from './wa.js';

const say = t => console.log(new Date().toISOString().slice(11, 19) + ' ' + t);
const base = cleanBase(process.env.SERVER_URL), key = (process.env.WA_BRIDGE_KEY || '').trim();
if (!base) { console.error('Set SERVER_URL to your app address, for example https://your-app.onrender.com'); process.exit(1); }
if (!key) { console.error('Set WA_BRIDGE_KEY to the same secret you put in Render > Environment.'); process.exit(1); }

const api = makeApi({ base, key });
let bridge = null, wa = null;
const proxy = { send: (j, t) => wa.send(j, t), groups: () => wa.groups() };
bridge = makeBridge({ api, wa: proxy, log: say });
wa = await connectWhatsApp({
  authDir: process.env.AUTH_DIR || './auth',
  pairNumber: (process.env.PAIR_NUMBER || '').replace(/[^0-9]/g, ''),
  log: say,
  onOpen: () => { say('WhatsApp connected.'); bridge.onOpen(); },
  onClose: () => { say('WhatsApp disconnected.'); bridge.onClose(); },
  onGroups: () => bridge.groupsChanged(),
  onCode: c => say('Pairing code: ' + c + '   (WhatsApp > Settings > Linked devices > Link a device > Link with phone number instead)'),
  onMessage: m => { bridge.onMessage({ id: m.id, jid: m.jid, fromMe: m.fromMe, ts: m.ts, text: textOf(m.message) }); },
  onQr: async qr => { say('Scan this code: WhatsApp > Settings > Linked devices > Link a device'); (await import('qrcode-terminal')).default.generate(qr, { small: true }); },
  onLoggedOut: () => { say('This device was logged out of WhatsApp. Delete the auth folder and start again to scan a new code.'); bridge.stop(); process.exit(2); }
});
bridge.start();
say('Bridge started. Waiting for WhatsApp...');
for (const s of ['SIGINT', 'SIGTERM']) process.on(s, () => { say('Stopping.'); bridge.stop(); wa.stop(); setTimeout(() => process.exit(0), 300); });

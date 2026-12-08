/* The bridge's brain (PM5). It knows nothing about WhatsApp itself: it is given `wa` (send a text to a group, list the groups) and `api` (the signal server), so it can be tested with fakes.
   What it does, and ONLY this:
   1. sends the server the list of groups the bot number is in (when it connects, every 5 minutes, and soon after a group changes)
   2. when the BOT NUMBER ITSELF types ".start signals" or ".stop signals" in a group, tells the server and posts the server's reply in that group
   3. asks the server for waiting signals every few seconds and sends each to its group, then confirms (or reports why not)
   Safety: messages from anyone else are never looked at beyond "is it from me"; no message text is stored or logged; at most maxPerMin messages a minute and a pause between messages;
   a message the server offers again (because a confirmation was lost) is never sent twice. */
export const COMMANDS = ['.start signals', '.stop signals'];

export function textOf(m) {
  let x = m && m.message; if (!x || typeof x !== 'object') return '';
  if (x.ephemeralMessage && x.ephemeralMessage.message) x = x.ephemeralMessage.message;
  const t = x.conversation || (x.extendedTextMessage && x.extendedTextMessage.text) || '';
  return typeof t === 'string' ? t : '';
}

export function parseCommand(text) {
  const t = String(text || '').trim().toLowerCase().replace(/\s+/g, ' ');
  return COMMANDS.includes(t) ? t : '';
}

const isGroup = j => typeof j === 'string' && /^[0-9A-Za-z._-]{5,60}@g\.us$/.test(j);

export function makeBridge({ api, wa, now = () => Date.now(), sleep = ms => new Promise(r => setTimeout(r, ms)), rand = Math.random, log = () => {}, timers = { set: setTimeout, clear: clearTimeout }, cfg = {} }) {
  const C = Object.assign({ pollMs: 4000, syncMs: 300000, gapMs: 2000, jitterMs: 1500, maxPerMin: 20, batch: 5, maxCmdAgeS: 60, maxText: 1000, backoffMax: 60000 }, cfg);
  let connected = false, polling = false, syncing = false, fails = 0, stopped = true, pollT = null, syncT = null, resyncT = null;
  const sentAt = []; const done = new Set(); const doneOrder = []; const seenMsg = new Set(); const seenOrder = [];
  function remember(id) { done.add(id); doneOrder.push(id); if (doneOrder.length > 300) done.delete(doneOrder.shift()); }
  function allowance() { const cut = now() - 60000; while (sentAt.length && sentAt[0] < cut) sentAt.shift(); return Math.max(0, C.maxPerMin - sentAt.length); }
  const why = e => String((e && e.message) || 'error').slice(0, 120);

  const me = {
    isConnected: () => connected,
    nextDelay: () => Math.min(C.backoffMax, C.pollMs * Math.pow(2, Math.min(fails, 6))),
    async syncGroups() {
      if (!connected || syncing) return false;
      syncing = true;
      try {
        const list = (await wa.groups() || []).filter(g => g && isGroup(g.jid)).map(g => ({ jid: g.jid, name: String(g.name || '').slice(0, 80), size: Number(g.size) || 0 }));
        if (!list.length) return false;
        await api.groups(list); return true;
      } catch (e) { log('groups sync failed: ' + why(e)); return false; } finally { syncing = false; }
    },
    async onMessage({ id, jid, text, fromMe, ts }) {
      if (fromMe !== true || !isGroup(jid)) return false;
      if (typeof ts === 'number' && ts > 0 && now() / 1000 - ts > C.maxCmdAgeS) return false;       // old history is never a command
      const cmd = parseCommand(text); if (!cmd) return false;
      if (typeof id === 'string' && id) { if (seenMsg.has(id)) return false; seenMsg.add(id); seenOrder.push(id); if (seenOrder.length > 300) seenMsg.delete(seenOrder.shift()); }          // the same message can arrive twice (live and again as history)
      try {
        const r = await api.command({ jid, text: cmd });
        if (r && r.ok === true && typeof r.reply === 'string' && r.reply) await wa.send(jid, r.reply.slice(0, C.maxText));
        return !!(r && r.ok === true);
      } catch (e) { log('command failed: ' + why(e)); return false; }
    },
    async pollOnce() {
      if (!connected || polling) return 0;
      const room = Math.min(C.batch, allowance()); if (room < 1) return 0;
      polling = true; let n = 0;
      try {
        const r = await api.outbox(room); fails = 0;
        for (const m of (r && Array.isArray(r.messages) ? r.messages : []).slice(0, room)) {
          if (!connected) break;
          const ok = m && typeof m.id === 'string' && m.id && isGroup(m.jid) && typeof m.text === 'string' && m.text.length > 0 && m.text.length <= C.maxText;
          if (!ok) { if (m && typeof m.id === 'string') await api.ack(m.id, false, 'bad message').catch(() => {}); continue; }
          if (done.has(m.id)) { await api.ack(m.id, true).catch(() => {}); continue; }               // offered again after a lost confirmation: already sent
          await sleep(C.gapMs + Math.floor(rand() * C.jitterMs));
          try { await wa.send(m.jid, m.text); sentAt.push(now()); remember(m.id); n++; }
          catch (e) { await api.ack(m.id, false, why(e)).catch(() => {}); continue; }
          await api.ack(m.id, true).catch(e => log('confirm failed: ' + why(e)));
        }
      } catch (e) { fails++; log('poll failed: ' + why(e)); }
      finally { polling = false; }
      return n;
    },
    onOpen() { connected = true; fails = 0; me.syncGroups(); },
    onClose() { connected = false; },
    groupsChanged() { if (resyncT) timers.clear(resyncT); resyncT = timers.set(() => { resyncT = null; me.syncGroups(); }, 5000); },
    start() {
      if (!stopped) return; stopped = false;
      const poll = async () => { if (stopped) return; await me.pollOnce(); if (!stopped) pollT = timers.set(poll, me.nextDelay()); };
      const sync = async () => { if (stopped) return; await me.syncGroups(); if (!stopped) syncT = timers.set(sync, C.syncMs); };
      pollT = timers.set(poll, C.pollMs); syncT = timers.set(sync, C.syncMs);
    },
    stop() { stopped = true; for (const t of [pollT, syncT, resyncT]) if (t) timers.clear(t); pollT = syncT = resyncT = null; connected = false; }
  };
  return me;
}

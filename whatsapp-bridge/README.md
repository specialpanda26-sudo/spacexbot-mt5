# WhatsApp bridge

Runs as the bot's own WhatsApp number and delivers signals to the groups you picked in the Admin panel (card "WhatsApp groups").
In any group, the bot number can type **.start signals** to start and **.stop signals** to stop. Only the bot number itself can do this; other people typing it do nothing.

## Read this first

- This uses an **unofficial** WhatsApp Web library (Baileys). That is against the WhatsApp terms and **the number can be banned**. Use a **separate number**, never your main one. Keep the volume low (the bridge sends at most 20 messages a minute and waits between messages).
- The bridge keeps the WhatsApp login in the `auth` folder. Anyone who copies that folder controls the number. It is in `.gitignore` so it is never pushed. Do not share it.
- It sends nothing to the server except: the list of group names, the two command words typed by the bot number, and whether each message was sent. It never reads or stores other chats.

## Set up (Termux on Android, or any computer with Node 20 or newer)

1. Render > your service > Environment: add `WA_BRIDGE_KEY` with a long random text (30+ characters), save, let it redeploy. Keep a copy of the text.
2. In Termux:

```
pkg update
pkg install nodejs git
termux-wake-lock
cd ~/spacexbot-mt5/whatsapp-bridge
npm install
```

3. Start it (put your real address and the same key):

```
export SERVER_URL=https://YOUR-APP.onrender.com
export WA_BRIDGE_KEY=the-same-long-text
node bridge.js
```

4. First time only: link the bot number.
   - **Bot WhatsApp is on another phone or the bridge runs on a computer:** a QR code appears. On the bot's phone: WhatsApp > Settings > Linked devices > Link a device, and scan it.
   - **Bot WhatsApp is on THIS phone (you cannot scan your own screen):** use a pairing code instead. Stop the bridge (Ctrl+C) and start it with the bot's number, digits only with the country code, for example Kenya:

```
export PAIR_NUMBER=2547XXXXXXXX
node bridge.js
```

   An 8 letter code is printed. In WhatsApp: Settings > Linked devices > Link a device > **Link with phone number instead**, and type the code.
5. When you see `WhatsApp connected.` open the Admin panel. The card shows **Bridge online** and the groups the number is in. Tick the groups, tick "Send signals to WhatsApp groups", tap Save, then Test.

Next times only steps 3's two `export` lines (no PAIR_NUMBER needed) and `node bridge.js`. Keep Termux open (or use `termux-wake-lock`). If the phone sleeps the bridge stops and signals wait on the server; any that wait more than 10 minutes are dropped (a late signal is worse than none).

## If something is wrong

- **"Bridge offline" in the card:** the bridge is not running, or SERVER_URL or the key is wrong. The bridge prints `poll failed: HTTP 401` for a wrong key, `HTTP 503` if Render has no `WA_BRIDGE_KEY`, and `network` if it cannot reach the server.
- **"This device was logged out":** WhatsApp removed the link. Delete the `auth` folder and link again (step 4).
- **No groups in the card:** the number is in no groups yet, or the bridge was just started. Wait a minute. Typing .start signals in a group from the bot number also adds that group.
- **The number got banned:** use another number. Fewer groups and fewer signals lower the risk but do not remove it.

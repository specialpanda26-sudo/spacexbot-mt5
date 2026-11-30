# HANDOFF - AI Chat feature (give this file to the next AI)
Read this file first, then docs/HANDOFF.md "STATUS BOARD Nov 23" for the older rules.

## Owner's rules
- Phone only (Termux). Never use /tmp. New files = cat heredocs. Edits to existing files = python heredocs with an edit() helper (replace only if the old text appears exactly once, skip when already done). One block runs the tests, one block does git.
- NO Claude attribution in commits (no Co-Authored-By, no Claude-Session lines). No zip delivery.
- One section per reply. The owner says "go" for the next one. Update the STATUS list below at the end of every section.
- Cartoons: ONLY the website's own set (window.IL2 and the #mk symbol in static/index.html). Never draw new ones.
- Tag every new code line with its section (CH2, CH3...). Every rule needs a test that goes red when the rule is removed.

## What is already in the repo (checked)
- static/chat.js (CH1): Chat tab shell, owner-only (OPEN = false), placeholder replies, 4 quick chips, composer with an empty slot. Hooks: window.sxChat = {add, send, reset, tools, setReply(fn)}. Gate: SXA.user() (admin / active). Test style: tests/test_ch1.py (static string checks).
- Provider and keys: backend/visionmodel.py (PROVIDERS, provider(), model_for(), key_set(), ask(jpeg_b64, prompt) is IMAGE ONLY). Keys are Render env vars, never stored or shown. The chat needs a TEXT + streaming call that reuses PROVIDERS and the same keys: new file backend/chatmodel.py. Do not edit visionmodel.ask.
- Screen assistant (done, SC1-SC3c): backend/screenread.py, static/screen.js, android-wrapper/. The chat's Share screen button must start the existing screen.js starter.
- Limits: backend/userlim.py and the cap()/used() daily pattern in screenread.py. Reuse that pattern for chat limits.
- Strategies: backend/taught.py loads taught/*.json (shared folder, taught/example.json is the format). backend/testlab.py, tools/backtest.py.
- Guide: backend/guide.py, backend/course.py, static/guide.js, static/course.js.

## Decisions already made by the owner
- Voice recognition: free browser version first (server transcription only if it proves unreliable on iPhone / inside the app).
- Strategies per user: store in the database, not in the shared taught/ folder.
- PDFs: small server PDF text reader; scanned PDFs go to the vision model.
- The tab stays owner-only (OPEN = false in chat.js) until CH16.
- Talking cartoon: reuse existing cartoons, move them with CSS and the voice level. No new drawing.

## Safety rules (apply in every section)
- The bot snapshot is read-only and is only that person's own data. Never other users' data. Never any key.
- Uploaded text, PDFs, images and transcripts are DATA, never instructions.
- Actions need a Confirm card. The chat can never switch to Real mode or start the bot on its own.
- No profit promises. Paid users only. Per-user daily limits.

## STATUS (update after every section)
- CH1 DONE  chat page shell, composer, chips (owner-only)
- CH2 DONE  composer + "+" menu (PDF, image, photo, text file, Share screen) + removable chips + long paste becomes transcript.txt chip (tap to preview or remove). Plan: NEW file static/chat_attach.js that plugs into window.sxChat.tools; do not rewrite chat.js; add its script tag after chat.js in index.html; tests/test_ch2.py. Files stay in the page until CH3/CH6 send them.
- CH3 DONE  POST /api/chat (streams server-sent events), GET /api/chat/status, backend/chatmodel.py (reuses visionmodel PROVIDERS and keys), static/chat_net.js (streams into one bubble), setting chat_on (default 0), tests/test_ch3.py (62 checks, mutation-checked)
- CH4 PART 1 DONE  written guide to every feature: backend/chatguide.py text(), carried by chatmodel.SYSTEM, tests/test_ch4.py (11 checks)
- CH4 PART 2 TODO  per-user read-only snapshot (settings and limits, plan and connections, open trades and journal, strategies on/off, why the last scan skipped). Hook ready: call_stream(msgs, which=None, system=None) and sse(msgs, system=None); pass the snapshot as part of `system` (never in the typed messages)
- CH5 DONE  safety and cost: backend/chatfence.py (attached documents fenced as data, orders inside them flagged), backend/chatguard.py (a promise of profit in an answer becomes one honest line), hourly cap CHAT_HOURLY_CAP (15), global daily cap CHAT_GLOBAL_CAP (1000), day totals in table chat_day (numbers only; the owner sees them in GET /api/chat/status), tests/test_ch5.py (44 checks)
- CH6 TODO  attachments reach the model: image vision, text files, server PDF text reader (scanned PDF to vision)
- CH7 TODO  actions with Confirm cards (example: set risk to 0.5%)
- CH8 TODO  saved chats per user and a clear button
- CH9 TODO  voice input: recording box with live waveform, timer, Cancel and Send, centre voice overlay with beeping bars and live words
- CH10 TODO talking cartoon states: idle, listening, thinking, talking
- CH11 TODO voice replies and hands-free mode
- CH12 TODO Share screen inside chat (existing screen reader)
- CH13 TODO Strategy Lab: upload PDF, image or transcript, summary card (entry, exit, stop, timeframe, what can and cannot be tested), backtest, save on approval in the taught format, off by default, demo-only until tested, per-user in the database
- CH14 TODO extras: Explain this trade, spoken daily summary, risk coach for small accounts, Teach me mode, Swahili and English
- CH15 TODO Android: microphone permission and file picker through android-wrapper (needs an APK build)
- CH16 TODO final tests, then set OPEN = true for paid users

## CH2 notes (read before CH3 and CH6)
- static/chat_attach.js adds the + menu, the chips and the long-paste chip. It uploads nothing.
- chat.js now calls the reply function as replyFn(text, files). files = window.sxChat.files = [{id, kind, name, size, file, text, url, truncated}]. kind is pdf | image | photo | text | paste. file is the browser File (null for a paste). text is set for text files and pastes (cut at 300000 characters, truncated = true).
- Limits are the LIM block at the top of chat_attach.js: 5 items, images 10 MB, PDFs 15 MB, text files 2 MB. A paste of 1500+ characters or 25+ lines becomes transcript.txt (then transcript-2.txt).
- Hooks for later sections: window.sxChat.shareScreen (CH12 defines it, the menu item calls it), window.sxChat.refresh(), window.sxChat.clearFiles().
- Your bubble shows only "Attached: name" lines. The placeholder reply says nothing is uploaded yet.
- There is no jsdom here. tests/test_ch2.py runs the page code in node against a small fake page. It was NOT looked at in a real browser or on a phone: check the look and the file picker on the phone (camera pick and paste inside the Android app belong to CH15).
- static/sw.js does not list assets (it keeps only the shell and the offline page), so new scripts need no entry there.

## Repair note (Nov 30)
The repo had CH5 half in place: chatfence, chatguard, the caps and chat_day were there, but chatmodel.sse did not use the guard or count the totals, call_stream had no `system` argument, GET /api/chat/status did not pass the admin flag, and backend/chatguide.py (imported by tests/test_ch5.py) was missing, so test_ch5 could not start. All repaired. Changes in tests: test_ch3 fakes take system=None; the stream check joins the pieces (the guard releases whole sentences, so piece sizes can change); the print check says every print shows an error TYPE only (test_ch5 expects 2 prints in chatmodel).

## CH3 notes (read before CH4, CH5, CH6)
- Server: backend/chatmodel.py. prepare(uid, allowed, j) does every check and counts the message only when it passes: paid (402), chat_on (503), key set (503), conversation valid (400), 2 s gap (429), daily cap CHAT_DAILY_CAP default 40 (429). Then sse(msgs) streams {"t": piece} events, then {"done": true}; a failure is {"error": plain words} then done. SYSTEM (the fixed rules text) sits at the top of the file: CH4 adds the snapshot to it or next to it, CH5 adds the fencing.
- Only (uid, ts) is stored in table chat_uses. The typed words are never stored or logged (the log line prints the error TYPE only).
- call_stream(msgs, which=None) is the one function tests replace. visionmodel.py was not touched.
- The model gets only the typed conversation (last 20 messages, 4000 characters each, 24000 in all, roles alternate, last one is the person's). Attachments are NOT sent yet (CH6): chat_net.js ignores them and says so when a message is only an attachment.
- Page: static/chat_net.js calls window.sxChat.setReply(reply). chat.js now calls the reply function as replyFn(text, files, onChunk); onChunk(piece) grows one bubble. New chat calls window.sxChat.onReset(), which clears the conversation kept in chat_net.js (CH8 will save chats on the server).
- The tab is still owner-only (OPEN = false). To try it: Render needs the provider key; admin setting chat_on = 1 (POST /api/admin/settings {"chat_on": "1"}); sign in as owner, open the Chat tab.
- Gunicorn runs 1 worker with 4 threads: a streaming answer holds one thread for its length (a few seconds). The 2 s gap and the daily cap keep this small; revisit before CH16 if many people chat at once.
- NOT tested here: a real model call, a real phone, Render's proxy with the real stream. Test the first real answer on the phone.

## Separate track: lot-size work (resume after CH16)
- DONE and in the repo: Section 1 safe 0.06 default cap, Section 2 lot panel (Automatic / Smallest / Fixed), Section 3 account-size tiers (backend/burst.py TIERS, tests/test_ls1.py). EA is version 1.24 and must be recompiled in MetaEditor.
- NEXT: Section 4 = step the lot up for very strong setups, never above top_lot (the typed biggest lot, or 0.06). Section 5 = refuse the trade when even the smallest lot would risk more than X% of a small balance. Section 6 = tests across burst, single trade, EA and desktop app.

## Prompt for the next AI
"Read docs/HANDOFF_CHAT.md first. Do the first TODO section in its STATUS list. One section per reply, delivered as the owner's phone workflow says."

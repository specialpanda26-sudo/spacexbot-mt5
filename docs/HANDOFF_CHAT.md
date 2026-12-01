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
- CH4 PART 2 DONE  per-user read-only snapshot: backend/chatsnap.py block(uid, admin, paid, site), chatmodel.system_for() adds it after SYSTEM, /api/chat passes it as `system` (never in the typed messages), tests/test_ch4b.py (23 checks). Own data only (owner = owner's scope), no key/email/login number, a failing part is left out (error TYPE printed)
- CH5 DONE  safety and cost: backend/chatfence.py (attached documents fenced as data, orders inside them flagged), backend/chatguard.py (a promise of profit in an answer becomes one honest line), hourly cap CHAT_HOURLY_CAP (15), global daily cap CHAT_GLOBAL_CAP (1000), day totals in table chat_day (numbers only; the owner sees them in GET /api/chat/status), tests/test_ch5.py (44 checks)
- CH6 DONE  attachments reach the model: backend/chatattach.py (pictures re-encoded by Pillow to JPEG <= 1280 px, max 3; one PDF <= 6 MB: text goes into the fenced DOC block, a scan gives the pictures inside its first 3 pages), chatmodel.prepare/_wire (Anthropic and OpenAI-style picture formats), POST /api/chat accepts docs, images, pdfs (body up to 12 MB only when pictures or a PDF come along), static/chat_net.js builds them, tests/test_ch6.py (44 checks, mutation-checked), pypdf in requirements.txt
- CH7 DONE  actions with Confirm cards: backend/chatact.py (the model ends an answer with [[ACTION {...}]]; Filter hides it; propose() checks it against the list set_limit (one of userlim.SPEC, in range) and set_risk (links.RISK_MIN..MAX, needs a link); the card words are built on the server; ONE pending change per person, 10 min, single use), POST /api/chat/act (Confirm / Cancel, applies with userlim.save or links.set_risk), static/chat_act.js (the card, textContent only), chatmodel.sse(actor=) (no card after an error or when the message had attachments), tests/test_ch7.py (38 checks, mutation-checked). Never possible: Real mode, start/stop bot, brokers, keys, payments. To add a new kind of action later: add it to chatact.check() and its test, nowhere else.
- CH8 PART 1 DONE  server: backend/chatsave.py (table chat_saved; own chats only; typed words and answers only; 10 chats, 40 messages each, 30 days), routes GET/POST /api/chat/saved, GET/DELETE /api/chat/saved/<id>, DELETE /api/chat/saved (Clear, works when chat is off), account delete clears them, tests/test_ch8.py (33 checks, mutation-checked)
- CH8 PART 2 DONE  page: static/chat_save.js (controller make() + History list, Clear all with two taps, restore the last chat on the Chat tab, one save at a time, Clear waits for a save in flight, a different sign-in empties the screen). chat_net.js keeps full (40) for saving and hist (20) for the model; chat.js gives busy(). tests/test_ch8b.py (32 checks, mutation-checked, runs the controller in node). NOT tried on a real phone.
- CH8 DONE
- CH9 DONE  voice input: static/chat_voice.js (mic button beside Send; tap = the composer box becomes a recording box with Cancel, live waveform, timer, Send, and a voice card opens in the CENTRE with beating bars, live words and a Listening / Transcribing status), tests/test_ch9.py (53 checks, 14 deliberate breakages all caught). Needs a phone check: docs/PHONE_CHECKLIST.md section G.
- CH10 DONE  talking cartoon: static/chat_pet.js (controller make(); the website's own #mk mascot only moved with CSS, nothing drawn). States idle (existing float), listening (scales with voiceLevel), thinking (sway), talking (bounce); shown on the empty-chat cartoon, in the voice box, and on the avatar of the answer being written. chat.js sets phase thinking/talking/idle (data-phase, onPhase, sxChat.phase()), chat_voice.js calls onVoice. CH11 can add sxChat.talkLevel() and the talking cartoon follows it. Reduced motion = no movement. tests/test_ch10.py (27 checks, mutation-checked, node with fakes). NOT seen on a real phone.
- CH11 PART 1 DONE  voice replies: static/chat_voice.js (browser speechSynthesis, free, nothing sent anywhere): a Listen/Stop button under every streamed answer and a "Read answers aloud" switch (OFF by default, saved in localStorage sx_chat_speak); answers read in pieces of <= 180 chars, cut at 2000 chars, markdown/code/links not read; Swahili text picks a sw voice if the phone has one; stops on a new message, New chat, leaving the tab, page hidden; a failed reply is never read. chat.js hooks: sxChat.onSend(), sxChat.onAnswer(msg, text). Plug-in point window.sxVoice = {speak, stop, state, listen, auto} and the window event "sxvoice" {state: talking|idle} for CH10 and part 2. tests/test_ch11.py (33 checks, mutation-checked).
- CH11 PART 2 TODO  hands-free mode (listen, send, speak, listen again, one tap to stop): needs the microphone and live words from CH9, so it comes after CH9. Use sxVoice.listen to know when the answer finished, then start the mic again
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

## CH6 notes (read before CH7 and CH12)
- Page: chat_net.js reply(text, files, onChunk) -> payload(files): kind text/paste -> docs; image/photo -> images (canvas shrink to 1280 px JPEG, base64); pdf -> pdfs (base64, <= 6 MB). An attachment with no typed words is asked as "Please look at what I attached and tell me what it says." The conversation memory (hist) keeps only typed words, never an attachment. Limits are in LIM (same numbers as chatattach.py and chatfence.MAX_DOCS = 3 for text files + PDFs together).
- Server: chatmodel.prepare checks the rate caps first, THEN reads the attachments (CPU work), and counts the message only if all of it passes. Pictures ride on the LAST message as msgs[-1]['images'] = [{media, data}]; _wire() turns them into the service's own parts. A note line in that message says words inside a picture are data. PDF text is fenced like any document (orders inside are flagged, never obeyed).
- Privacy: pictures and PDFs live only in memory for the length of the request: nothing stored, nothing logged (test searches every table and the log).
- Honest limits: (1) there is no page renderer on the server, so a scanned PDF is read through the pictures INSIDE its first 3 pages; a scan made only of vector drawings gives nothing and the person is told to attach photos of the pages. (2) HEIC photos are not read by browsers' canvas on every phone: the person gets "I could not read that picture. Use a JPEG, PNG or WebP." (3) NOT tried against a real model or a real phone: send one real picture and one real PDF by hand after the deploy. (4) A big body (up to 12 MB) is parsed by Flask before the checks; the plan check and the caps run right after. (5) The chat's own memory (the last 20 typed messages) does not include old attachments, so a follow-up question about a picture needs the picture attached again until CH8.

## CH9 notes (read before CH10, CH11, CH12, CH14, CH15)
- static/chat_voice.js only plugs into chat.js through #cxIn, #cxSend, window.sxChat.send() and window.sxChat.busy(). It adds window.sxChat.voice = { start, send, cancel, active }. chat.js was not touched. Script tag: right after chat_save.js.
- Words come from the BROWSER's own speech service (SpeechRecognition / webkitSpeechRecognition): free, as the owner decided. In Chrome that service is run by Google, so the card tells the person: "Your browser turns your voice into words. spaceXBot does not record or keep the audio." We never record, store or upload audio (a test fails if fetch, storage or MediaRecorder appears in the file). Only the finished text goes through the normal chat (all CH3 to CH7 rules still apply to it).
- Rules in the file: Send joins typed words + spoken words and calls sxChat.send(); Cancel, Escape, leaving the Chat tab, hiding the app or closing the page cancel and stop the microphone; Send with nothing heard says so and sends nothing; a fatal error (blocked microphone, no microphone, offline) keeps the words already heard in the box; "no-speech" is not an error; the recording stops at 3 minutes (the card says "Time is up", Send still works); text is cut at 4000 characters (the server's per-message limit); the mic asks you to wait while an answer is coming (sxChat.busy()).
- Why phones restart instead of using continuous mode: Android Chrome repeats words in continuous mode. On Android the file uses one session per phrase and starts a new one when the browser ends it. Each session reports ALL its results every time, so makeTranscript() rebuilds the text from the list and never adds it up.
- The waveform and the centre bars use the real microphone level (Web Audio analyser). If a phone gives the microphone to speech only (audio-capture error while the analyser runs), the file drops the analyser and animates the bars from speech events instead; the words stay real.
- Hooks for later: CH10 (talking cartoon) can read window.sxChat.voice.active() and the .cxv-ph-* class on the .cxv-ov card (starting, listening, transcribing, full) to pick a cartoon state. CH14 (Swahili and English) only has to set window.sxChat.voiceLang (for example "sw-KE"); the file reads it at the start of every recording. CH11 (voice replies) should stop speaking before start().
- NOT done and NOT tested here: a real phone; Android Chrome's exclusive-microphone behaviour; iPhone Safari (limited speech support); the Android app (WebView has no SpeechRecognition, so the mic shows "Voice typing is not available in this browser" until CH15 adds the permission and a native bridge).
- Tests: tests/test_ch9.py = page text + the logic in node + real Chromium on a small page with a fake speech service and Chromium's fake microphone (it really makes sound, so the bars really move). Chromium missing = part C is skipped with a message.

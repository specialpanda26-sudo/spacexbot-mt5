# Final check on a real phone (Section 10)

Do these in order after a Render deploy. Tick each one. Nothing here claims the bot makes money: only a backtest on real data (tools/backtest.py --solo) can say that, and a demo account comes before real money.

## A. Before the phone (5 minutes, in a browser)
1. Render > your service > Environment. Open the site /admin > Health. Every red line in the Setup check must be fixed or understood (the check shows variable NAMES only, never values). Must be set: DATABASE_URL, BASE_URL (https://), EA_KEY, ADMIN_EMAILS, SUPABASE_URL + SUPABASE_ANON_KEY, PAYHERO or your payment keys, FCM_SERVICE_ACCOUNT (without it no push), BROKER_KEY + DERIV_APP_ID if you use Deriv.
2. GitHub > repo > Settings > Secrets and variables > Actions: these 5 must exist: ANDROID_KEYSTORE_BASE64, ANDROID_KEYSTORE_PASSWORD, ANDROID_KEY_ALIAS, ANDROID_KEY_PASSWORD, GOOGLE_SERVICES_JSON_BASE64 (the last one or the APK has no push). In Termux: `gh secret list`.
3. The repo is public (the update pop-up and the download links read the GitHub release). Actions > Build Android APK finished green and Releases has the newest app-<n>.
4. Open the site once so Render wakes up (free Render sleeps after 15 minutes idle; ping /healthz from a free uptime monitor if you want it awake).

## B. Install and sign in (phone)
5. Install the newest spacexbot.apk from Releases. Open it. Sign in with a test account. The chip must not say Offline for more than a few seconds.
6. Allow notifications when asked. Admin panel > Phone alerts > send the test push. It must arrive as a banner (app open) and as a notification (app closed). Tap it: the right screen opens.
7. Leave the app closed for a while, open it again: you must NOT be logged out. If you see "Your session ended", note the time and tell the next AI.

## C. Update pop-up
8. Push any small change so a new build number is released. Open the old app: "New build N - you have M" card, Update now and Maybe later work. The text must not say "fixes".
9. If no pop-up shows when you expect one: the app keeps the reason (Settings area / SXBUpdate.status()): "no release found", "up to date", "the app version cannot be read" or "the update check failed". Send that sentence.

## D. Home screen states (cartoon + speech bubble must say the same thing)
10. No plan: lock picture, bubble "The bot is locked. Choose a plan to switch it on."
11. With a plan, bot stopped: clock picture, bubble "The bot is stopped. Tap Start bot."
12. Loss limit hit (set a very small limit on a demo account): shield picture, bubble and grey line give the server sentence.
13. Profit at or above the Daily target (Bot tab box, default $3): party picture and the numbers. This only celebrates; it does not stop the bot.
14. Saturday/Sunday with only gold/forex listed: moon picture and the market-closed sentence.
15. Look at the animations once. If anything feels too busy, tell the next AI which one (the fix is one line).

## E. Trading path (demo account only, Real mode OFF)
16. Connect tab: Deriv or the MT5 bridge shows connected; "<broker> is connected" card appears once.
17. Account card shows Demo. Bot tab > Start. Bot status card says in plain words what it is doing or why it is not trading.
18. Wait for or force one demo trade. Check: it appears in Trades, Journal, Stats and the P&L card, a push arrives to the right phone (owner trades go to admin phones only), and tapping the trade opens its chart pop-up.
19. Stop the bot: it must stay stopped after you close and reopen the app.

## F. Money and plans
20. Pay for a plan with a real M-Pesa number that is NOT yours (the owner's own number is the case that already worked). The STK prompt must arrive, the plan must activate, a receipt email must arrive.
21. "Your plan ends soon" shows within 3 days of the end, "Your plan has ended" after it, each once.

## G. Chat voice (CH9)
22. Chat tab: tap the microphone next to Send. The phone asks once for the microphone: allow it. A full-screen voice card must open with a cartoon, green bars and the word "Listening...", and the bottom must show Cancel, a moving waveform, a timer and Send.
23. Say one sentence. The bars must move with your voice and your words must appear on the card as you speak.
24. Tap Send: your words must appear as your message and the answer must come.
25. Record again, stop talking for about 10 seconds, then talk again. All your words must be there, each ONCE (no repeated words). On an Android phone, say three short sentences with a pause between them and check each one is there once.
26. Record, then tap Cancel: nothing is sent. Record, then press the phone's Back button or switch to another tab or app: the recording must stop and the phone's microphone indicator must go off.
27. Deny the microphone (browser site settings) and tap the mic: a plain message says it is blocked.
28. Inside the Android app (not Chrome): tapping the mic says "Voice typing is not available here". That is expected until CH15.
29. If the bars stay flat while the words still appear, write down the phone model and the browser: some phones give the microphone to speech only.
30a. Settings or the language choice set to Swahili: speak Swahili. The words must come out as Swahili.

## H. Chat voice replies and hands-free (CH11)
30. Chat tab: ask any question. When the answer is finished, a small Listen button must appear under it. Tap it: the phone reads the answer aloud and the button says Stop. Tap Stop: it goes quiet at once. The little cartoon must bounce while it talks.
31. Turn on the speaker switch next to the + button (it must look pressed). Ask again: the answer must be read by itself, without tapping Listen. Close the app and open it again: the switch must still be on. Turn it off: no more reading.
32. While an answer is being read, send a new message or tap New chat or switch to another tab: the voice must stop at once.
33. Ask something in Swahili ("Habari, nina pesa kidogo, nifanyeje?"). It must be read in a Swahili voice if the phone has one. Tell the next AI which voice you heard.
34. Tap the headset switch. The voice box opens and a green "Hands-free: listening" line shows above the box. Say a question and stop talking: after about 2 seconds it must send by itself, the answer must be written and read aloud, and ONLY AFTER the voice stopped the voice box must open again. The phone must NOT hear its own voice (no strange extra words in your next message).
35. Say nothing for 20 seconds: hands-free must stop and say so. Start it again, then tap Cancel in the voice box: it must stop. Start it again and tap the headset switch: it must stop and the microphone indicator must go off.
36. Ask "set my daily loss limit to 2" with hands-free on: the Confirm card must appear and NOTHING must change until you tap Confirm with your finger.
37. Let hands-free run about 12 turns: it must stop by itself and say so. If the bars stay flat or it sends too early or too late, write down the phone model and the browser.

## I. Share screen in chat (CH12)
38. Chat tab > + > Share screen, signed in with an active plan. Chrome on a computer or phone: the browser asks which tab or window to share. Choose your chart. A bar "Sharing your screen" with Read now and Stop sharing must appear above the box and one chat bubble must say sharing started.
39. Within about 20 seconds a bubble must show what the bot thinks (headline, sentence, market, support and resistance). Tap Read now: a new read comes (the same read twice is not repeated).
40. Open the Bot tab while sharing: the Screen assistant card shows Watching and no chat bubbles jump into view. Come back to Chat: the next read appears.
41. Tap Stop sharing: the bar goes, one bubble says it stopped, the browser's sharing indicator goes off. Also try cancelling the browser's picker: a bubble says "Sharing was cancelled. Nothing was sent."
42. Without a plan (or with the screen assistant switched off): + > Share screen says why in one bubble and nothing starts.
43. Inside the Android app: + > Share screen starts the floating bubble and the chat says so. The answers appear in the bubble, not in the chat (expected until CH15).
44. Hands-free voice on while sharing: screen reads are NOT read aloud and do not count as your message.

## J. Strategy Lab (CH13)
45. Chat tab: attach a PDF (or a picture of a strategy, or a pasted transcript) that describes a trading idea and ask "Turn this into a strategy for the bot". The answer must explain when it buys, when it sells, the stop and the timeframe, and say what the bot cannot test. NO card may appear in this message.
46. Type "test it on gold". A card "Test strategy ..." must appear with Buy when / Sell when / Stop loss / Timeframe / Can be tested / Not testable lines and Confirm / Cancel. Cancel: nothing runs. Ask again, Confirm: after a few seconds the answer shows Trades, wins, average R and says what the test leaves out.
47. A result with fewer than 20 trades must say it is too few to judge. A positive result must NOT sound like a promise.
48. Type "save it". The Save card shows your last test and "OFF and for a demo account only". Confirm: "Saved ... It is OFF". Ask "which strategies have I saved?": it lists it as not running.
49. Ask it to save a strategy with a rule that makes no sense (for example a made-up indicator): a card with no buttons explains what the bot cannot read.
50. Type "delete rsi_bounce" (your own name): Delete card, Confirm, gone. Saved strategies must NOT change how the bot trades.
51. Write down the first sentence of any answer that sounded like advice or a promise, and any rule the model wrote that was not in your document.

## K. Chat extras (CH14)
52. Open a new chat. Three extra chips must show: Explain my last trade, My daily summary (read aloud), Check my risk. Above the box there must be a Language button and a Teach me button.
53. Tap Explain my last trade (after at least one closed trade): the answer must name the market, how it was opened, the stop and target and how it ended, using the bot's own reasons, and must say what it does not know. With no trades it must say there is nothing to explain.
54. Tap My daily summary: at most 5 short sentences about the last 24 hours, then the phone reads it aloud ONCE. Turn hands-free on and tap it again: it must not be read twice.
55. Tap Check my risk with a small demo balance: the answer must show your risk per trade, what 3 and 5 losses in a row would cost, and any flag, and end with ONE next step. If it suggests a new risk, a Change card must appear and nothing changes until you tap Confirm.
56. Tap Language until it says Kiswahili: ask a question in English. The answer must be in Swahili with market names and button names unchanged. Chips change to Swahili. Tap again for English, then Auto (the answer follows the language you write in).
57. Switch Teach me on and say "I am new": the answer must teach ONE idea, give a made-up example and ask ONE question. It must never promise profit or tell you to buy or sell.
58. Close and reopen the app: the language and Teach me choices must still be as you left them. Tell the next AI if any Swahili sentence sounded wrong, and the exact words.

## L. Phone mode (PM1, PM2)
59. As a subscriber (not the owner): Connect tab > Phone mode, enter a balance, turn it on. With the owner's bot sending a burst, you must see ONE card for it, not one per entry.
60. A signal the owner's trade already closed must show the chip Ended and only a Skip button. Tapping Take on an old open one must still work inside 15 minutes.
61. Start your Deriv bot (or Binance bot), then try to turn Phone mode on: it must refuse and name the bot. Turn the bot off: it must work.
62. As the owner: Admin panel, near the top, the card "Phone mode: which signals to send". Choose Burst only, tap Save: a toast says Phone mode signals: Burst only.
63. As the subscriber: the Phone mode card now says "Right now the owner sends burst signals only." Normal signals disappear from the list (ones you already took or skipped stay). A new burst signal arrives as a notification, a new normal signal does not.
64. As the owner choose Bot signals only: the opposite. Choose Everything: both again. Write down anything that did not match.

## M. WhatsApp groups (PM4)
65. Admin panel, near the top: a card "WhatsApp groups". Before the bridge exists it must say "Bridge offline". Without WA_BRIDGE_KEY on Render it must say where to add it; with the key set it must say the bridge is not running.
66. Tick "Send signals to WhatsApp groups" and tap Save: a toast says WhatsApp settings saved. Reload the panel: it is still ticked. Untick, Save: off again.
67. Change the source (Everything / Burst only / Bot signals only), tap Save, reload: it is kept. Make a change and do NOT save: wait 20 seconds, the card must not undo your change.
68. (After the bridge is running, PM5) The groups of the bot number appear with their size. Tick two groups and Save. Tap Test on one: the group gets "Test message from your signal bot" within a few seconds and the log shows TEST and sent.
69. When the owner's bot finds a signal: ticked groups get BUY or SELL with entry, stop loss and take profit; the log shows it with burst or bot and the status. Unticked groups get nothing.
70. In a group, from the bot number, type .start signals: the group appears ticked in the card (after the next refresh) and the bot replies. Type .stop signals: unticked. Anyone else typing these words must do nothing.

## N. WhatsApp bridge (PM5)
71. Use a SEPARATE WhatsApp number for the bot (it can be banned). In Render add WA_BRIDGE_KEY (at least 16 characters, a long random text), wait for the redeploy. If it is shorter the Admin card says the key is too short. In Termux: pkg install nodejs git, cd whatsapp-bridge, npm install. It must finish without errors. Write down any error line.
72. Start it with SERVER_URL and WA_BRIDGE_KEY set (README step 3). With a wrong key it must print poll failed: HTTP 401 and keep trying; with the right key no error. If the bot's WhatsApp is on the SAME phone use PAIR_NUMBER (README step 4) and type the 8 letter code in WhatsApp > Linked devices > Link with phone number instead.
73. After linking it prints WhatsApp connected. The Admin panel card must change to Bridge online and list the bot number's groups with their sizes (within a minute). Write down if a group name or size is wrong.
74. Tick one test group, tick Send signals to WhatsApp groups, tap Save, tap Test: the group must receive Test message from your signal bot within about 10 seconds and the card log must show TEST and sent.
75. In that group, from the bot number, type .stop signals: the bot must reply Signals stopped for this group and the card must untick it (within 20 seconds). Type .start signals: it replies and the card ticks it again. Ask a friend in the group to type .stop signals: NOTHING must happen.
76. When the owner's bot finds a real signal: the ticked group must get BUY or SELL with entry, stop loss and take profit within a few seconds, ONE message per signal (a burst is one message). Check the log row says burst or bot correctly and the source choice (Everything / Burst only / Bot only) is respected.
77. Close Termux for 15 minutes while signals come: nothing sent late afterwards (signals older than 10 minutes are dropped). Start it again: it reconnects without a new code. Then in WhatsApp > Linked devices remove the device: the bridge must say This device was logged out. Write down anything that did not match.

Write down every item that failed with the exact text on the screen. Give that list to the next AI together with docs/HANDOFF.md.

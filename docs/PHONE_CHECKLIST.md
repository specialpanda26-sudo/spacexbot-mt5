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
22. Chat tab: tap the microphone next to Send. The phone asks once for the microphone: allow it. The box must turn into a recording box (X, moving waveform, timer, green arrow) and a card must open in the middle of the screen with green bars.
23. Say one sentence. The bars must move with your voice, the words must appear (grey first, then solid), and the status must switch between Listening and Transcribing.
24. Tap the green arrow: your words must appear as your message and the answer must come.
25. Record again, stop talking for about 10 seconds, then talk again. All your words must be there, each ONCE (no repeated words).
26. Record, then tap the X: nothing is sent. Record, then switch to another tab or app: the recording must stop and the phone's microphone indicator must go off.
27. Deny the microphone (browser site settings) and tap the mic: a plain message says it is blocked.
28. Inside the Android app (not Chrome): the mic shows "Voice typing is not available in this browser". That is expected until CH15.
29. If the bars stay flat while the words still appear, write down the phone model and the browser: some phones give the microphone to speech only.

## H. Chat voice replies and hands-free (CH11)
30. Chat tab: ask any question. When the answer is finished, a small Listen button must appear under it. Tap it: the phone reads the answer aloud and the button says Stop. Tap Stop: it goes quiet at once. The little cartoon must bounce while it talks.
31. Turn on the speaker switch next to the + button (it must look pressed). Ask again: the answer must be read by itself, without tapping Listen. Close the app and open it again: the switch must still be on. Turn it off: no more reading.
32. While an answer is being read, send a new message or tap New chat or switch to another tab: the voice must stop at once.
33. Ask something in Swahili ("Habari, nina pesa kidogo, nifanyeje?"). It must be read in a Swahili voice if the phone has one. Tell the next AI which voice you heard.
34. Tap the headset switch. The voice box opens and a green "Hands-free: listening" line shows above the box. Say a question and stop talking: after about 2 seconds it must send by itself, the answer must be written and read aloud, and ONLY AFTER the voice stopped the voice box must open again. The phone must NOT hear its own voice (no strange extra words in your next message).
35. Say nothing for 20 seconds: hands-free must stop and say so. Start it again, then tap Cancel in the voice box: it must stop. Start it again and tap the headset switch: it must stop and the microphone indicator must go off.
36. Ask "set my daily loss limit to 2" with hands-free on: the Confirm card must appear and NOTHING must change until you tap Confirm with your finger.
37. Let hands-free run about 12 turns: it must stop by itself and say so. If the bars stay flat or it sends too early or too late, write down the phone model and the browser.

Write down every item that failed with the exact text on the screen. Give that list to the next AI together with docs/HANDOFF.md.

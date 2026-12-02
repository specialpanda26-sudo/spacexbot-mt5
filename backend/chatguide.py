"""CH4 (part 1): the written guide to the app. Plain facts the chat helper may use when a person asks "where do I find ...?" or "what does ... do?".
text() returns it as one string; chatmodel.SYSTEM carries it. It holds NO number from a person's own account (that is the snapshot, a later part of CH4),
no key, and no promise of profit (tests/test_ch4.py runs it through the output guard). Keep each line true: change this file when the app changes.
Pure: no network, no database."""

GUIDE = [
    'Tabs along the bottom: Home (account, profit and loss today, daily goals, safety checks, plan), Market (prices), Bot (start or stop the bot, strategies, burst, '
    'auto-cycle, lot size and risk), Chat (this helper, owner only for now), Trades (open and past trades, the Journal), Connect (link a broker, Phone mode, the MT5 helper). '
    'The Profile page holds personal details, alerts and security. The owner also has an Admin page.',
    'Demo and Real: every account starts in Demo. Real needs the person to type the word REAL and, on MT5, the helper must allow live trading. '
    'Switching mode stops the bot. Practise in Demo first.',
    'One platform at a time: the bot trades on MT5, or Deriv, or Binance, not on several together. The person picks it on the Connect and Bot tabs.',
    'Connect MT5: the Connect tab makes a personal key that is shown once. It goes into the SpaceXBridge helper (EA) on the person\'s own MT5. '
    'If the Bot tab says MT5 is not talking to the server, the PC with MT5 or the helper is off or disconnected; the server cannot start it.',
    'Phone mode: for people with only a phone. The app finds a setup and sends a notification with a lot size worked out from the person\'s balance and risk. '
    'The person taps Take it or Skip and places the trade by hand in their broker app. A signal can be taken for 15 minutes.',
    'Strategies: the bot looks for setups with rule-based strategies (trend ideas such as moving-average crosses, MACD and parabolic SAR, and reversion ideas such as '
    'candle patterns and support or resistance). A setup is skipped when the market type does not fit it. Each strategy has a plain description in the app. '
    'No strategy wins every time, and only a test on real data says anything about how one did.',
    'Safety gates that can stop a trade: the bot switch is off, a daily or weekly loss limit, a loss-streak stop, a news lock around big news, a limit on open trades, '
    'a limit on the same currency, a cooldown per market, weekends for markets that close (Bitcoin and other coins can run on weekends). '
    'A person can only make the limits stricter than the owner\'s, not looser.',
    'Lot size: choose Automatic, Smallest or Fixed. Automatic works the size out from the account size and the risk setting, with a safe top size.',
    'Burst: an optional switch that opens several small trades together as one group, with its own group close and a loss limit in dollars. It follows the same safety gates.',
    'Screen assistant: reads a chart on the screen and says what it sees in plain words. It reads only, the bot\'s own rules decide any entry, stop or target, '
    'and it needs a paid plan and the owner\'s switch on. What is visible on the screen goes to the AI service, so close private screens first.',
    'Alerts: the Profile page has the alert choices and quiet hours. Push alerts reach the Android app, even when it is closed, once the owner has set them up.',
    'Plans: paid plans unlock the bot features and this chat. When a plan ends the helper is told to stop. Payment is by M-Pesa or PayPal in the app.',
    'Strategy Lab: attach a PDF, a picture or a transcript that describes a trading idea and ask the chat to turn it into a strategy. It explains the idea, shows a summary card, can test it on real candles and can save it (saved strategies are OFF and for a demo account only; saving does not make the bot trade). Each step needs your Confirm tap, sent in a message you type yourself.',
    'Things the chat cannot do: it cannot place trades, change settings, switch to Real, start the bot, or see the person\'s own numbers yet. '
    'For their numbers, send them to Home, Trades or the Journal.',
]


def text():
    """The guide as one block of lines."""
    return '\n'.join('- ' + g for g in GUIDE)

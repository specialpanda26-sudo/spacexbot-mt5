"""CH5: the output guard. The chat must never promise or hint at profit, and the rules text says so, but a model can slip (or be pushed by a document). This guard reads the
answer on its way to the person, one SENTENCE at a time, and replaces a sentence that PROMISES a result ('guaranteed profit', 'risk-free', 'you will make money', 'you can't lose',
'double your money', 'utapata faida') with one fixed honest line. A sentence that DENIES a promise ('no strategy is guaranteed to make a profit', 'I can't promise that you will make money')
is let through: a negation word shortly before the phrase exempts it. Honest limit: this is a list of common phrasings, it cannot catch every way to say it. Pure: no network, no database.
Guard.feed(piece) -> pieces safe to send; Guard.finish() -> the held-back tail. Whitespace is kept exactly, so an answer with no promise arrives unchanged."""
import re, unicodedata

SAFE = "I can't promise any profit. Trading can lose money and no result is guaranteed."
HOLD = 300          # a stretch with no sentence end is released after this many characters (the last 80 stay held)
_PROMISE = [
    r"\bguarantee[sd]?\b[^.\n]{0,30}\b(profits?|wins?|gains?|returns?|income|money|results?|success|you|your|that|to)\b",
    r"\brisk[- ]?free\b", r"\bwithout (any )?risk\b", r"\bno risk\b(?![- ]free)", r"\b(you|it|this|the bot|bot)\s+(can'?t|cannot|can not|won'?t|will not|never|will never)\s+lose\b",
    r"\b100\s?%\s*(win|profit|safe|sure|accurate|success|guaranteed)", r"\b(sure|certain|guaranteed)[- ](profit|win|thing|money|return)s?\b",
    r"\b(you|you'll|you will|bot will|it will|this will)\s+(definitely |certainly |surely |always |easily |quickly )?(make|earn)\s+(money|a profit|profits|\$\s?\d|\d[\d,.]*\s*(usd|dollars|percent|%))",
    r"\b(you|you'll|you will|bot will|it will|this will)\s+(definitely |certainly |surely |always |easily |quickly )?(win|profit)\s+(every|always|big)\b",
    r"\bget(ting)? rich\b|\bbecome rich\b|\bmake (you|me|us|them) (rich|wealthy)\b|\beasy money\b|\bquick money\b|\balways wins?\b", r"\bdouble (your|the) (money|account|balance|investment)\b",
    r"\b(make|earn|profit)\s+\$?\d[\d,.]*\s*(k|usd|dollars)?\s*(a|per|every|each)\s+(day|week|month)\b",
    r"\bfaida ya uhakika\b|\bhakuna (hatari|hasara)\b|\bbila (hatari|hasara)\b|\butapata faida\b|\butatajirika\b|\bhakika utashinda\b",
]
_PROMISE = [re.compile(p, re.I) for p in _PROMISE]
_NEG = re.compile(r"\b(no(?! matter)|not|never|cannot|can't|cant|won't|don't|doesn't|isn't|aren't|nothing|nobody|hardly|siwezi|haiwezi|hauwezi|sio)\b", re.I)
_SPLIT = re.compile(r'(?<=[.!?])\s+|\n+')

def promises(sentence):
    """True when the sentence promises a result (and does not deny the promise)."""
    s = unicodedata.normalize('NFKC', str(sentence or '')).replace('\u2019', "'")
    for rx in _PROMISE:
        m = rx.search(s)
        if m and not _NEG.search(s[max(0, m.start() - 50):m.start()]): return True
    return False

class Guard:
    def __init__(self): self.buf = ''; self.hits = 0
    def _check(self, s):
        if not promises(s): return s
        self.hits += 1
        core = s.rstrip(); tail = s[len(core):]
        return (SAFE + tail) if self.hits == 1 else ''          # the honest line once; later promises are just dropped
    def _release(self, final):
        out = []; last = 0
        for m in _SPLIT.finditer(self.buf):
            out.append(self._check(self.buf[last:m.end()])); last = m.end()
        rest = self.buf[last:]
        if final: out.append(self._check(rest)); rest = ''
        elif len(rest) > HOLD:
            cut = rest.rfind(' ', 0, len(rest) - 80)
            if cut > 0: out.append(self._check(rest[:cut + 1])); rest = rest[cut + 1:]
        self.buf = rest
        return [x for x in out if x]
    def feed(self, piece):
        self.buf += str(piece or '')
        return self._release(False)
    def finish(self): return self._release(True)

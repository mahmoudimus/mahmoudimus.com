"""Build-time typography for the featured post cards."""

import math
import re
from collections import Counter
from html.parser import HTMLParser

from . import seedint


_STYLES = ("orbits", "current", "echo")
_PALETTES = (
    ("#123ed9", "#f6f9ff", "#9dfbf1"),
    ("#142920", "#f0ffcf", "#bdff54"),
    ("#ffe5cf", "#32143a", "#e94218"),
)
_STOP = set("""
    about above after again all also and another any are around because been before
    being both but can could did does down each either even every first for from
    had has have here how into its just like made make many more most much never
    new next not now off one only other our out over same see should some still
    such than that the their them then there these they this those through time
    too two under very was were what when where which while who why will with
    without would you your
""".split())
_WORD = re.compile(r"[^\W\d_][^\W_]*(?:[-'’][^\W_]+)*")


class _Prose(HTMLParser):
    """Keep inline technical terms, skip code listings and non-prose markup."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"pre", "script", "style", "svg", "nav"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"pre", "script", "style", "svg", "nav"}:
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _words(text):
    return [w for w in _WORD.findall(text) if 3 <= len(w) <= 22 and w.casefold() not in _STOP]


def _terms(title, content):
    parser = _Prose()
    parser.feed(content)
    parser.close()
    topic = _words(title)
    words = _words(" ".join(parser.parts)) or topic or ["Notes"]
    counts = Counter(w.casefold() for w in words)
    titles = {w.casefold() for w in topic}
    spelling = {}
    for word in words:
        spelling.setdefault(word.casefold(), word)

    def score(key):
        return math.log2(1 + counts[key]) * (2.6 if key in titles else 1)

    return [spelling[k] for k in sorted(counts, key=score, reverse=True)[:16]]


def featured_covers(articles):
    """Keep the newest occurrence of each choice and fill gaps on repeats."""
    cards = [cover_art(article) for article in articles[:3]]
    for field, options in (("style", _STYLES), ("palette", _PALETTES)):
        # Reserve later cards' unique choices before assigning replacements.
        preferred = {card[field] for card in cards}
        unused = iter(option for option in options if option not in preferred)
        seen = set()
        for card in cards:
            if card[field] in seen:
                card[field] = next(unused)
            seen.add(card[field])
    return cards


def cover_art(article):
    # Separate bits of the same stable hash choose the layout and palette.
    # Editing prose changes the lettering without reshuffling the card.
    seed = seedint("cover:" + (article.slug or article.title))
    terms = _terms(article.title, article.content or "")
    rest = terms[1:] or terms
    ribbon = " / ".join(rest) + " / "
    return {
        "style": _STYLES[seed % len(_STYLES)],
        "palette": _PALETTES[(seed >> 24) % len(_PALETTES)],
        "key": terms[0],
        "caption": " + ".join(rest[:4]).upper(),
        "ribbon": ribbon * (1 + 240 // len(ribbon)),
        "seed": seed,
        "waves": [round((64 + seed % 90) * math.sin((i + seed % 8) * .17))
                  for i in range(-3, 19)],
    }

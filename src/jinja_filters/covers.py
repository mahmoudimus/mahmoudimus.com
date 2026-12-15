"""Build-time typography for the featured post cards."""

import math
import re
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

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


# Publication order. Each frontmatter value pins both choices.
_ROTATION = {
    "echo-blue": ("echo", _PALETTES[0]),
    "orbits-green": ("orbits", _PALETTES[1]),
    "current-peach": ("current", _PALETTES[2]),
}


def _save_cover(source, choice):
    path = Path(source)
    data = path.read_bytes()
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    if path.suffix == ".rst":
        end = data.index(newline * 2)
        field = ":cover: "
    else:
        if not data.startswith(b"+++" + newline):
            raise ValueError(f"Missing frontmatter in {path}")
        end = data.index(newline + b"+++")
        field = "Cover: "
    path.write_bytes(data[:end] + newline + (field + choice).encode() + data[end:])


def assign_covers(articles, *, persist):
    """Pelican supplies published posts newest first. Anchor on the newest pin."""
    cycle = tuple(_ROTATION)
    pins = {i: a.cover for i, a in enumerate(articles) if hasattr(a, "cover")}
    for i, name in pins.items():
        if name not in cycle:
            raise ValueError(f"Invalid Cover {name!r} in {articles[i].source_path}")
    # Advance from the newest pin for batches, then work backwards for gaps.
    first = next(iter(pins), 0)
    offset = first + cycle.index(pins.get(first, cycle[0]))
    for i, article in enumerate(articles):
        if i in pins:
            offset = i + cycle.index(pins[i])
            continue
        choice = cycle[(offset - i) % len(cycle)]
        if i > first and choice == pins.get(i + 1):
            # A backfill between two pins can use the third design.
            choice = next(c for c in cycle if c not in (articles[i-1].cover, choice))
        article.cover = choice
        if persist:
            _save_cover(article.source_path, article.cover)


def featured_covers(articles):
    """Keep the newest occurrence of each choice and fill gaps on repeats."""
    cards = [cover_art(article) for article in articles[:3]]
    if any(hasattr(article, "cover") for article in articles[:3]):
        return cards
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
    style, palette = _ROTATION.get(getattr(article, "cover", None),
                                   (_STYLES[seed % len(_STYLES)],
                                    _PALETTES[(seed >> 24) % len(_PALETTES)]))
    terms = _terms(article.title, article.content or "")
    rest = terms[1:] or terms
    ribbon = " / ".join(rest) + " / "
    return {
        "style": style,
        "palette": palette,
        "key": terms[0],
        "caption": " + ".join(rest[:4]).upper(),
        "ribbon": ribbon * (1 + 240 // len(ribbon)),
        "seed": seed,
        "waves": [round((64 + seed % 90) * math.sin((i + seed % 8) * .17))
                  for i in range(-3, 19)],
    }

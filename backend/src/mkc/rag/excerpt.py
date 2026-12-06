"""A passage's short excerpt: the sentences that best match the query (MKC-394, decision 191).

A law Absatz can run to thousands of characters (MsbG § 2 is one sentence of some 30 numbered
terms), so the page shows a bounded excerpt and keeps the full Absatz (`quote`) behind a
"Show all" toggle.

- Blank text (empty or whitespace only, of any length) gives `""` (MKC-490, decision 210;
  it narrows decision 191's "a text that fits is returned unchanged").
- Any other text of at most `MAX_EXCERPT_CHARS` is its own excerpt, unchanged.
- Otherwise the Absatz is split into sentences: the text after its first line when that line
  is a heading in the chunker's shape (`§ 9 ...`, `§§ 7 bis 9 ...`, or a numbered section such
  as `2.1 ...` of at most 120 characters), else the whole text, first line included (a
  preamble chunk has no heading line; MKC-490, decision 211). A period ends a sentence only
  when whitespace and a capital letter, "(", "§" or a quote mark follow, and the word before
  it is no abbreviation ("Abs.", "Nr.", "z. B.", a single letter) and no list number
  ("..., 25. Zählpunkt"; "Modul 2. Die ..." does end one).
- Each sentence scores the number of the query's terms it holds (stop words and words under
  `MIN_TERM` characters left out; a word matches a term when it starts with the term less its
  last two letters, for terms of six letters or more, so "getrennter" matches "getrennte").
  The best sentences, and others that score at least half as much, are taken best first
  while they fit, then shown in text order; non-adjacent ones are joined with " … ".
- No sentence matches: the leading sentences that fit. A best sentence longer than the bound:
  a window of it, cut at word boundaries around the first matching word, with "…" at a cut.
"""

import re
from collections.abc import Sequence

from mkc.rag.chunking import _PARAGRAPH, _SECTION, _SECTION_MAX_LINE

MAX_EXCERPT_CHARS = 400
"""The longest excerpt, in characters, joiners and ellipses included."""

GAP = " … "
"""Joins two sentences that are not next to each other in the text."""

ELLIPSIS = "…"

MIN_TERM = 3
"""Shorter query words are no terms ("2" in "Modul 2" would match every "(2)" and "Nr. 2")."""

LEAD = 80
"""In a window over one long sentence, how much text may stand before the matching word."""

_ABBREVIATIONS = frozenset({
    "abs", "anh", "art", "bspw", "buchst", "bzw", "ca", "evtl", "ggf", "inkl", "kap", "lit",
    "nr", "rn", "usw", "vgl", "ziff", "zzgl",
})  # fmt: skip
_MONTHS = frozenset({
    "januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september",
    "oktober", "november", "dezember",
})  # fmt: skip
_STOP_WORDS = frozenset({
    "aber", "als", "am", "an", "auch", "auf", "aus", "bei", "bin", "bis", "das", "dass", "dem",
    "den", "der", "des", "die", "du", "ein", "eine", "einem", "einen", "einer", "eines", "er",
    "es", "für", "gilt", "hat", "ich", "im", "in", "ist", "mein", "meine", "meinen", "meiner",
    "mit", "nach", "nicht", "oder", "sich", "sie", "sind", "so", "über", "um", "und", "unter",
    "vom", "von", "was", "wann", "warum", "welche", "welcher", "wer", "wie", "wird", "werden",
    "zu", "zum", "zur",
})  # fmt: skip
_END = re.compile(r"[.!?](?=\s+[A-ZÄÖÜ(§„\"])")
_NEXT_WORD = re.compile(r"\s+(\S+)")
_LIST_NUMBER = re.compile(r"(?:^|[,;:]|\b(?:ist|sind|oder|und))\s+\d+[a-z]?$")
_LIST_LEAD = 4
"""How far before the whitespace in front of a number `_LIST_NUMBER` can start: its longest
lead-in ("sind", "oder")."""
_WORD = re.compile(r"[^\W_]+")


def _skip_back(body: str, at: int, *, space: bool) -> int:
    """The start of the run of whitespace (`space`) or non-whitespace characters ending at
    `at`."""
    while at > 0 and body[at - 1].isspace() == space:
        at -= 1
    return at


def _is_end(body: str, at: int) -> bool:
    """Whether the mark at `at` ends a sentence (see the module docstring).

    Only the text back to the whitespace before the previous word is read, never the whole
    text before the mark: every mark `_END` finds is followed by whitespace, so the runs read
    for two marks do not overlap and `sentences` stays linear (MKC-490, decision 212)."""
    if body[at] != ".":
        return True
    word_start = _skip_back(body, at, space=False)
    word = body[word_start:at].lstrip('([„"')
    if word.casefold() in _ABBREVIATIONS or (len(word) == 1 and word.isalpha()):
        return False
    if word[:1].isdigit():
        gap = _skip_back(body, word_start, space=True)
        if _LIST_NUMBER.search(body, max(0, gap - _LIST_LEAD), at):
            return False
        following = _NEXT_WORD.match(body, at + 1)
        if following and following.group(1).casefold().strip(",.") in _MONTHS:
            return False
    return True


def _is_heading(line: str) -> bool:
    """Whether `line` has a chunk heading's shape (`mkc.rag.chunking`): a `law` paragraph
    heading, or a `sections` section heading of at most `_SECTION_MAX_LINE` characters."""
    if _PARAGRAPH.match(line):
        return True
    return len(line) <= _SECTION_MAX_LINE and _SECTION.match(line) is not None


def sentences(body: str) -> list[str]:
    """`body` split into sentences, whitespace collapsed; never an empty one."""
    found: list[str] = []
    start = 0
    for mark in _END.finditer(body):
        if _is_end(body, mark.start()):
            found.append(body[start : mark.end()])
            start = mark.end()
    found.append(body[start:])
    return [s for s in (" ".join(part.split()) for part in found) if s]


def _terms(query: str) -> list[str]:
    words = (w.casefold() for w in _WORD.findall(query))
    return list(dict.fromkeys(w for w in words if len(w) >= MIN_TERM and w not in _STOP_WORDS))


def _stem(term: str) -> str:
    return term[:-2] if len(term) >= 6 else term


def _matches(word: str, terms: Sequence[str]) -> bool:
    folded = word.casefold()
    return any(folded.startswith(_stem(t)) for t in terms)


def _score(sentence: str, terms: Sequence[str]) -> int:
    words = [w.casefold() for w in _WORD.findall(sentence)]
    return sum(1 for t in terms if any(w.startswith(_stem(t)) for w in words))


def _render(chosen: Sequence[int], parts: Sequence[str]) -> str:
    out = ""
    previous: int | None = None
    for index in sorted(chosen):
        if previous is not None:
            out += " " if index == previous + 1 else GAP
        out += parts[index]
        previous = index
    return out


def _window(sentence: str, terms: Sequence[str], limit: int) -> str:
    """A part of one long `sentence` within `limit`, cut at spaces, starting up to `LEAD`
    characters before its first matching word (or at its start)."""
    hit = next((m.start() for m in _WORD.finditer(sentence) if _matches(m.group(0), terms)), 0)
    start = 0
    if hit > LEAD:
        space = sentence.find(" ", hit - LEAD, hit)
        start = space + 1 if space >= 0 else hit
    prefix = ELLIPSIS + " " if start else ""
    room = limit - len(prefix)
    rest = sentence[start:]
    if len(rest) <= room:
        return prefix + rest
    room -= len(ELLIPSIS) + 1
    cut = rest.rfind(" ", 0, room + 1)
    piece = rest[:cut] if cut > 0 else rest[:room]
    return prefix + piece.rstrip() + " " + ELLIPSIS


def excerpt(text: str, query: str, limit: int = MAX_EXCERPT_CHARS) -> str:
    """The sentences of `text` that best match `query`, within `limit` characters."""
    if not text.strip():
        return ""
    if len(text) <= limit:
        return text
    first, newline, rest = text.partition("\n")
    parts = sentences(rest if newline and rest.strip() and _is_heading(first) else text)
    terms = _terms(query)
    scores = [_score(part, terms) for part in parts]
    best = max(scores)
    ranked = sorted(
        (i for i, score in enumerate(scores) if score and 2 * score >= best),
        key=lambda i: -scores[i],
    )
    if not ranked:  # nothing matches: the leading sentences
        ranked = list(range(len(parts)))
        chosen: list[int] = []
        for index in ranked:
            if len(_render([*chosen, index], parts)) > limit:
                break
            chosen.append(index)
    else:
        chosen = []
        for index in ranked:
            if len(_render([*chosen, index], parts)) <= limit:
                chosen.append(index)
    if chosen:
        return _render(chosen, parts)
    return _window(parts[ranked[0]], terms, limit)

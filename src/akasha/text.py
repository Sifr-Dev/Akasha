"""Deterministic tokenization and stemming.

The retrieval stack must produce identical output on every machine and every
run. Tokenization therefore uses a fixed ASCII word pattern and a vendored
Porter stemmer rather than a locale-sensitive library.
"""

from __future__ import annotations

import re

_WORD_RE = re.compile(r"[a-z0-9]+")

#: Tokens ignored when measuring query coverage for answer support. They are
#: still indexed by BM25: removing them from the index is a ranking decision,
#: not a correctness one, and keeping them makes phrase-level questions work.
STOPWORDS = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "many",
        "much",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "too",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
    }
)


class PorterStemmer:
    """The 1980 Porter stemming algorithm, implemented in pure Python.

    Only used on lowercase ASCII tokens. It is intentionally single-threaded
    and stateless between calls.
    """

    def __init__(self) -> None:
        self.b = ""
        self.k = 0
        self.k0 = 0
        self.j = 0

    def cons(self, i: int) -> bool:
        ch = self.b[i]
        if ch in "aeiou":
            return False
        if ch == "y":
            return True if i == self.k0 else not self.cons(i - 1)
        return True

    def m(self) -> int:
        n = 0
        i = self.k0
        while True:
            if i > self.j:
                return n
            if not self.cons(i):
                break
            i += 1
        i += 1
        while True:
            while True:
                if i > self.j:
                    return n
                if self.cons(i):
                    break
                i += 1
            i += 1
            n += 1
            while True:
                if i > self.j:
                    return n
                if not self.cons(i):
                    break
                i += 1
            i += 1

    def vowelinstem(self) -> bool:
        return any(not self.cons(i) for i in range(self.k0, self.j + 1))

    def doublec(self, j: int) -> bool:
        if j < self.k0 + 1 or self.b[j] != self.b[j - 1]:
            return False
        return self.cons(j)

    def cvc(self, i: int) -> bool:
        if i < self.k0 + 2 or not self.cons(i) or self.cons(i - 1) or not self.cons(i - 2):
            return False
        return self.b[i] not in "wxy"

    def ends(self, s: str) -> bool:
        length = len(s)
        if length > self.k - self.k0 + 1 or self.b[self.k - length + 1 : self.k + 1] != s:
            return False
        self.j = self.k - length
        return True

    def setto(self, s: str) -> None:
        self.b = self.b[: self.j + 1] + s + self.b[self.k + 1 :]
        self.k = self.j + len(s)

    def r(self, s: str) -> None:
        if self.m() > 0:
            self.setto(s)

    def step1ab(self) -> None:
        if self.b[self.k] == "s":
            if self.ends("sses"):
                self.k -= 2
            elif self.ends("ies"):
                self.setto("i")
            elif self.b[self.k - 1] != "s":
                self.k -= 1
        if self.ends("eed"):
            if self.m() > 0:
                self.k -= 1
        elif (self.ends("ed") or self.ends("ing")) and self.vowelinstem():
            self.k = self.j
            if self.ends("at"):
                self.setto("ate")
            elif self.ends("bl"):
                self.setto("ble")
            elif self.ends("iz"):
                self.setto("ize")
            elif self.doublec(self.k):
                self.k -= 1
                if self.b[self.k] in "lsz":
                    self.k += 1
            elif self.m() == 1 and self.cvc(self.k):
                self.setto("e")

    def step1c(self) -> None:
        if self.ends("y") and self.vowelinstem():
            self.b = self.b[: self.k] + "i" + self.b[self.k + 1 :]

    _STEP2 = (
        ("ational", "ate"),
        ("tional", "tion"),
        ("enci", "ence"),
        ("anci", "ance"),
        ("izer", "ize"),
        ("bli", "ble"),
        ("alli", "al"),
        ("entli", "ent"),
        ("eli", "e"),
        ("ousli", "ous"),
        ("ization", "ize"),
        ("ation", "ate"),
        ("ator", "ate"),
        ("alism", "al"),
        ("iveness", "ive"),
        ("fulness", "ful"),
        ("ousness", "ous"),
        ("aliti", "al"),
        ("iviti", "ive"),
        ("biliti", "ble"),
        ("logi", "log"),
    )

    def step2(self) -> None:
        for suffix, replacement in self._STEP2:
            if self.ends(suffix):
                self.r(replacement)
                return

    _STEP3 = (
        ("icate", "ic"),
        ("ative", ""),
        ("alize", "al"),
        ("iciti", "ic"),
        ("ical", "ic"),
        ("ful", ""),
        ("ness", ""),
    )

    def step3(self) -> None:
        for suffix, replacement in self._STEP3:
            if self.ends(suffix):
                self.r(replacement)
                return

    _STEP4 = (
        "al",
        "ance",
        "ence",
        "er",
        "ic",
        "able",
        "ible",
        "ant",
        "ement",
        "ment",
        "ent",
        "ion",
        "ou",
        "ism",
        "ate",
        "iti",
        "ous",
        "ive",
        "ize",
    )

    def step4(self) -> None:
        for suffix in self._STEP4:
            if self.ends(suffix):
                if suffix == "ion" and (self.j < self.k0 or self.b[self.j] not in "st"):
                    return
                if self.m() > 1:
                    self.k = self.j
                return

    def step5(self) -> None:
        self.j = self.k
        if self.b[self.k] == "e":
            a = self.m()
            if a > 1 or (a == 1 and not self.cvc(self.k - 1)):
                self.k -= 1
        if self.b[self.k] == "l" and self.doublec(self.k) and self.m() > 1:
            self.k -= 1

    def stem(self, word: str) -> str:
        if len(word) <= 2 or not word.isalpha():
            return word
        self.b = word
        self.k = len(word) - 1
        self.k0 = 0
        self.step1ab()
        self.step1c()
        self.step2()
        self.step3()
        self.step4()
        self.step5()
        return self.b[: self.k + 1]


_STEMMER = PorterStemmer()


def stem(word: str) -> str:
    return _STEMMER.stem(word.lower())


def raw_tokens(text: str) -> list[str]:
    """Lowercase ASCII alphanumeric tokens, in text order, with duplicates."""
    return _WORD_RE.findall(text.lower())


def tokenize(text: str) -> list[str]:
    """Return stemmed tokens in text order, preserving duplicates.

    Order matters: BM25 term counts and phrase-adjacent features depend on it.
    """
    return [stem(token) for token in raw_tokens(text)]


def term_set(text: str) -> set[str]:
    return set(tokenize(text))


def index_tokens(text: str) -> list[str]:
    """Stemmed tokens with stopwords removed; used by both retrievers."""
    return [token for token in tokenize(text) if token not in _STOPWORD_STEMS]


def raw_index_tokens(text: str) -> list[str]:
    """Lowercase surface tokens whose stems are not stopwords."""
    return [token for token in raw_tokens(text) if stem(token) not in _STOPWORD_STEMS]


def content_terms(text: str) -> list[str]:
    """Unique stemmed query terms with stopwords removed, in stable order."""
    seen: set[str] = set()
    result: list[str] = []
    for token in tokenize(text):
        if token in _STOPWORD_STEMS or token in seen:
            continue
        seen.add(token)
        result.append(token)
    return result


def stems_match(left: str, right: str) -> bool:
    """Exact stem equality, or a conservative prefix match.

    Porter leaves some derivational pairs with different stems, such as
    ``dimension`` and ``dimens``. When the shorter stem is at least six
    characters and prefixes the longer one, treat them as the same concept.
    Shorter prefixes are excluded to avoid collapsing unrelated short words.
    """
    if left == right:
        return True
    shorter, longer = (left, right) if len(left) <= len(right) else (right, left)
    return len(shorter) >= 6 and longer.startswith(shorter)


_STOPWORD_STEMS = frozenset(stem(word) for word in STOPWORDS)

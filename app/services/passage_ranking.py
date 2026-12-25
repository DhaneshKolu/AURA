"""Rerank a bounded set of owned vector hits and focus the answer prompt."""

import re
from dataclasses import dataclass

from app.services.study_text import INSTRUCTION, usable_rewrite

# Terms used to request an answer should not count as passage evidence.
COMMON = frozenset(
    "a an and are as at be by can could did do does explain file for from give "
    "how i in is it its me my no not of on or our please say show that the "
    "their these they this to us was we what when where which who why will "
    "with without would you your".split()
)
TOKEN = re.compile(r"\w+(?:\+\+?|#)?")
NEGATION = re.compile(
    r"\b(?:no|not(?! only\b)|without|never|cannot|instead of)\b|n['’]t\b", re.I
)
BOUNDARY = re.compile(r"(?<=[.!?;])\s+|\n+")


def normalize(word):
    # Preserve capitalized standards such as HTTPS and suffixes on codes.
    if word.isupper() or any(c.isdigit() for c in word):
        return word.casefold()
    word = word.casefold()
    if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "is", "us")):
        return word[:-1]
    return word


@dataclass(frozen=True)
class PassageQuery:
    terms: frozenset[str]
    identifiers: frozenset[str]
    negative: bool
    affirmative: bool

    @classmethod
    def parse(cls, query):
        words = TOKEN.findall(query[:1200])
        terms = set()
        identifiers = set()
        for word in words:
            term = normalize(word)
            if term in COMMON or len(term) < 2:
                continue
            terms.add(term)
            if (
                word.endswith(("+", "#"))
                or (word.isupper() and len(word) <= 6)
                or (any(c.isdigit() for c in word) and not word.isdigit())
            ):
                identifiers.add(term)
        return cls(
            frozenset(terms),
            frozenset(identifiers),
            bool(NEGATION.search(query[:1200])),
            bool(re.search(r"\b(?:can|must|will)\b", query[:1200], re.I)),
        )

    def evidence(self, text):
        """Return lexical support and the position of the strongest local match."""
        if not self.terms:
            return 0.0, 0
        start = 0
        best, center = 0.0, 0
        for end in [m.start() for m in BOUNDARY.finditer(text)] + [len(text)]:
            sentence = text[start:end]
            matches = {}
            for token in TOKEN.finditer(sentence):
                term = normalize(token[0])
                if term in self.terms:
                    matches.setdefault(term, token.start())
            if matches:
                # A dense match on a nearby identifier (e.g. L2 for L1) is
                # weak evidence. Keep the original vector score in the response.
                exact = self.identifiers.intersection(matches)
                support = 0.10 * len(matches) / len(self.terms)
                if exact:
                    support += 0.27 * len(exact) / len(self.identifiers)
                if self.negative or self.affirmative:
                    negated = bool(NEGATION.search(sentence))
                    if self.negative == negated:
                        support += 0.11
                if support > best:
                    offsets = [matches[t] for t in exact] if exact else matches.values()
                    center = start + (min(offsets) + max(offsets)) // 2
                    best = support
            start = end
        return best, center


def candidate_limit(top_k):
    return max(top_k, min(36, max(8, 3 * top_k)))


def rerank(query, rows, limit):
    """SQL has already enforced ownership, document scope and readiness."""
    if len(rows) < 2:
        return rows[:limit]
    focus = PassageQuery.parse(query)
    return sorted(
        rows,
        key=lambda row: row["score"] + focus.evidence(row["content"])[0],
        reverse=True,
    )[:limit]


def excerpt(text, focus, budget):
    if budget < 3:
        return text[: max(0, budget)]
    if len(text) <= budget:
        return text
    _, center = focus.evidence(text)
    width = budget - 2
    start = min(max(center - width // 2, 0), len(text) - width)
    end = start + width
    # Avoid splitting words at either edge where possible.
    if start:
        space = text.find(" ", start, start + min(32, width // 4))
        if space != -1:
            start = space + 1
    if end < len(text):
        space = text.rfind(" ", end - min(32, width // 4), end)
        if space != -1:
            end = space
    return (
        ("…" if start else "")
        + text[start:end].strip()
        + ("…" if end < len(text) else "")
    )


def prompt_passages(query, chunks, budget=3200):
    """Limit evidence sent to Ollama without renumbering or modifying citations."""
    total = sum(len(row["content"]) for row in chunks)
    if not chunks or total <= budget:
        return chunks
    focus = PassageQuery.parse(query)
    # Short passages release their unused share for the longer ones.
    order = sorted(range(len(chunks)), key=lambda i: len(chunks[i]["content"]))
    selected = list(chunks)
    for rank, idx in enumerate(order):
        row = chunks[idx]
        text = excerpt(row["content"], focus, budget // (len(chunks) - rank))
        selected[idx] = dict(row, content=text)
        budget -= len(text)
    return selected


CITATION = re.compile(r"\[(?:source\s+)?(\d+)\]", re.I)


def plausible_answer(text, passages):
    """A lightweight sanity check against exactly what the model could see."""
    if not usable_rewrite(text, passages):
        return False
    for paragraph in re.split(r"\n\s*\n", text):
        refs = CITATION.findall(paragraph)
        if any(len(ref) > 3 or not 1 <= int(ref) <= len(passages) for ref in refs):
            return False
        candidates = [passages[int(ref) - 1] for ref in refs] if refs else passages
        body = CITATION.sub("", paragraph)
        # Short headings and numeric answers need no prose overlap test.
        if not refs and len(body.split()) < 5:
            continue
        words = PassageQuery.parse(body).terms
        if words and not any(
            words.intersection(PassageQuery.parse(p["content"]).terms)
            for p in candidates
        ):
            return False
    return True


def check_document_answer(query, answer, evidence):
    """Never synthesize replacement facts when the generated response fails."""
    if not answer.strip() or plausible_answer(answer, evidence):
        return answer, False
    focus = PassageQuery.parse(query)
    for i, row in enumerate(evidence, 1):
        content = row["content"]
        if content.strip() and not INSTRUCTION.search(content):
            quote = excerpt(content, focus, 420)
            return (
                f"I couldn’t verify the answer. Here’s a passage you can check.\n\n“{quote}” [{i}]",
                True,
            )
    return (
        "I couldn’t verify an answer. Try a more specific topic or another file.",
        True,
    )

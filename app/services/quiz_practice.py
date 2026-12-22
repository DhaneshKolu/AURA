"""Build practice from complete source sentences, retaining the exact evidence."""

import random
import re
from typing import NamedTuple

# Only match whole requests. A named topic or extra constraint needs the planner.
PRACTICE = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?"
    r"(?:(?:make|create|generate|give|prepare)(?: me)? (?:a )?)?"
    r"(?:quick )?(?P<kind>quiz me|test me|quiz|mcqs?|flash ?cards|multiple[- ]choice (?:quiz|questions?))"
    r"(?: (?:on|from|using|about|based on|for) "
    r"(?:(?P<answer>it|that|this|(?:this|that|the last|your last) (?:answer|summary|explanation))"
    r"|(?:my|this|these|the) (?:uploaded )?(?:files?|documents?|notes?)))?"
    r"(?: please)?[.!?]*",
    re.IGNORECASE,
)
STOP = set(
    "about after again before being between cannot could different during first "
    "following found given have having include including known often other should "
    "their these there those through under using where which while would without "
    "called example every important allows provides based system used this they "
    "with from into that when also will more than some such then".split()
)


class PracticeRequest(NamedTuple):
    tool: str
    from_answer: bool
    require_choices: bool


def practice_request(query: str) -> PracticeRequest | None:
    match = PRACTICE.fullmatch(" ".join(query.split()))
    if match:
        kind = match["kind"].lower()
        return PracticeRequest(
            "flashcards" if kind.startswith("flash") else "quiz",
            bool(match["answer"]),
            kind.startswith(("mcq", "multiple")),
        )


def _sentences(chunks):
    sentences = {}
    for chunk in chunks:
        lines = re.split(r"(?<=[.!?])\s+|\n+", chunk["content"])
        # Text chunks overlap and can start in the middle of a sentence.
        if chunk.get("chunk_index", 0) and len(lines) > 1:
            lines = lines[1:]
        for line in lines:
            line = " ".join(line.split())
            key = line.casefold()
            if (
                key in sentences
                or not 24 <= len(line) <= 240
                or not line.endswith(".")
                or len(line.split()) < 4
            ):
                continue
            words = re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b|\b[A-Z]{2,}\b", line)
            choices = [
                w for w in words if w.lower() not in STOP and key.count(w.lower()) == 1
            ]
            if choices:
                answer = max(choices, key=lambda w: (w.isupper(), len(w)))
                sentences[key] = (line, answer, chunk)
    return list(sentences.values())


def practice(chunks, request: PracticeRequest):
    """Return up to five items and their sources. Never invent distractors."""
    candidates = _sentences(chunks)
    terms = {answer.lower(): answer for _, answer, _ in candidates}
    rng = random.SystemRandom()
    rng.shuffle(candidates)
    seen = set()
    items = []
    sources = {}
    for line, answer, chunk in candidates:
        if answer.lower() in seen:
            continue
        question = "Complete the passage: " + line.replace(answer, "____", 1)
        if request.tool == "flashcards":
            item = {"question": question, "answer": line}
        else:
            text = line.lower()
            pool = [word for key, word in terms.items() if key not in text]
            options = []
            if len(pool) >= 3:
                options = [answer, *rng.sample(pool, 3)]
                rng.shuffle(options)
            elif request.require_choices:
                continue
            # With too few distinct terms, let the student type the missing word.
            item = {
                "question": question,
                "options": options,
                "correct_answer": answer,
                "explanation": line,
            }
        items.append(item)
        sources.setdefault(chunk["chunk_id"], chunk)
        seen.add(answer.lower())
        if len(items) == 5:
            break
    return items, list(sources.values())

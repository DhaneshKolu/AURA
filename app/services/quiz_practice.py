"""Build practice from complete source sentences, retaining the exact evidence."""

import random
import re
from typing import NamedTuple

from app.services.study_text import facts, sections

# Only match whole requests. A named topic or extra constraint needs the planner.
PRACTICE = re.compile(
    r"(?:(?:can|could|would) you )?(?:please )?"
    r"(?:(?:make|create|generate|give|prepare)(?: me)? (?:a )?)?"
    r"(?:quick )?(?P<kind>quiz me|test me|quiz|mcqs?|flash ?cards|multiple[- ]choice (?:quiz|questions?))"
    r"(?: (?:on|from|using|about|based on|for) "
    r"(?:(?P<answer>it|that|this|(?:this|that|the last|your last) (?:answer|summary|explanation))"
    r"|(?:my|this|these|the) (?:uploaded )?(?:pdfs?|files?|documents?|notes?|slides?)))?"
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


RELATION = re.compile(
    r"(?P<term>[A-Z][\w+’'./-]*(?: [\w+’'/-]+){0,3}) "
    r"(?P<action>avoids|prevents|resolves|delivers|distributes|maps|sends|enables|detects|"
    r"maximizes|minimizes|projects|provides|calculates|measures|uses|returns|protects|"
    r"converts|defines|ensures|guarantees|represents|stores|reduces|requires|controls|"
    r"determines|finds|supports|describes|translates|assigns|connects|verifies|transmits) "
    r"(?P<object>.+)"
)
COMPLEXITY = re.compile(r"(.{5,80}) takes (O\([^()]{1,18}\))")


def exercise(line):
    statement = line.rstrip(".! ")
    if match := COMPLEXITY.fullmatch(statement):
        action = match[1]
        if action.split()[0].endswith("ing"):
            action = action[0].lower() + action[1:]
        return f"What is the time complexity of {action}?", match[2], "cost"
    if match := re.fullmatch(
        r"(.+) with (\w+) leaves has (.+) internal nodes", statement
    ):
        return (
            f"How many internal nodes does a {match[1].lower()} with {match[2]} leaves have?",
            match[3],
            "count",
        )
    if match := RELATION.fullmatch(statement):
        term = match["term"]
        if (
            len(term) <= 34
            and term.casefold() not in STOP
            and term.casefold() not in match["object"].casefold()
        ):
            return f"What {match['action']} {match['object']}?", term, "term"
    if match := re.fullmatch(
        r"([A-Z][a-zA-Z-]+(?: [a-zA-Z-]+){0,2}) (?:are|is) (NOT )?closed under (.+)",
        statement,
    ):
        return (
            f"Which class is {match[2] or ''}closed under {match[3]}?",
            match[1],
            "class",
        )
    # Reserve cloze for complete prose with a distinctive missing term.
    words = re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b|\b[A-Z]{2,}\b", line)
    choices = [
        w
        for w in words
        if w.lower() not in STOP and statement.lower().count(w.lower()) == 1
    ]
    if not choices:
        return None
    answer = max(choices, key=lambda w: (w.isupper(), len(w)))
    return "Complete the passage: " + line.replace(answer, "____", 1), answer, "cloze"


def normalize_answer(value: str) -> str:
    """Allow ordinary keyboard variations in short typed answers."""
    value = " ".join(
        value.strip().casefold().replace("’", "'").replace("−", "-").split()
    )
    return re.sub(r"\s*([-+*/()])\s*", r"\1", value)


def practice(chunks, request: PracticeRequest):
    """Ask questions about complete claims and retain exact source evidence."""
    rng = random.SystemRandom()
    # A distractor should belong to the same subject and answer category.
    # Without section boundaries, keep choices within a single source passage.
    groups = sections(chunks)
    candidates = {}
    for index, chunk in enumerate(chunks):
        for line in facts(chunk["content"], clipped=bool(chunk.get("chunk_index", 0))):
            if item := exercise(line):
                group = next(
                    (g.title for g in groups if (index, line) in g.points), index
                )
                question, answer, kind = item
                candidates.setdefault(
                    line.casefold(), (question, answer, kind, line, chunk, group)
                )
    terms = {}
    questions = list(candidates.values())
    for _, answer, kind, _, _, group in questions:
        terms.setdefault((group, kind), {})[normalize_answer(answer)] = answer
    rng.shuffle(questions)
    # Prefer concrete questions and spread them across passages.
    seen = set()
    items = []
    sources = set()
    prompts = set()
    while questions and len(items) < 5:
        index = min(
            range(len(questions)),
            key=lambda i: (
                questions[i][2] == "cloze",
                questions[i][4]["chunk_id"] in sources,
            ),
        )
        question, answer, kind, line, chunk, group = questions.pop(index)
        if normalize_answer(answer) in seen or question.casefold() in prompts:
            continue
        if request.tool == "flashcards":
            item = {"question": question, "answer": line}
        else:
            options = []
            normalized = normalize_answer(line)
            pool = [
                word
                for key, word in terms[group, kind].items()
                if key not in normalized
            ]
            if len(pool) >= 3 and kind != "cloze":
                options = [answer, *rng.sample(pool, 3)]
                rng.shuffle(options)
            elif request.require_choices:
                continue
            item = {
                "question": question,
                "options": options,
                "correct_answer": answer,
                "explanation": line,
            }
        items.append(item)
        sources.add(chunk["chunk_id"])
        prompts.add(question.casefold())
        seen.add(normalize_answer(answer))
    return items, [chunk for chunk in chunks if chunk["chunk_id"] in sources]

"""Extractive practice for generic requests. Each solution reconstructs a source sentence."""

import random
import re

GENERIC = re.compile(
    r"(?:please )?(?:quiz me|test me|quick quiz|quiz|mcqs?)"
    r"(?: (?:on|from|using) (?:my|this|the) (?:uploaded )?(?:files?|documents?))?[.!?]*"
)
STOP = set(
    "about after again before being between cannot could different during first following found given have having include including known often other should their these there those through under using where which while would without called example every important allows provides based system used".split()
)


def quick_request(query):
    return bool(GENERIC.fullmatch(" ".join(query.lower().split())))


def practice(chunks):
    sentences = {}
    for chunk in chunks:
        for line in re.split(r"(?<=[.!?])\s+|\n+", chunk["content"]):
            line = " ".join(line.split())
            if not (
                36 <= len(line) <= 240 and line.endswith(".") and len(line.split()) >= 6
            ):
                continue
            words = re.findall(r"\b[A-Za-z][A-Za-z-]{3,}\b|\b[A-Z]{2,}\b", line)
            choices = [
                w
                for w in words
                if w.lower() not in STOP and line.lower().count(w.lower()) == 1
            ]
            if choices:
                sentences[line] = max(choices, key=lambda w: (w.isupper(), len(w)))
    rng = random.SystemRandom()
    lines = list(sentences)
    rng.shuffle(lines)
    seen = set()
    quiz = []
    for line in lines:
        answer = sentences[line]
        if answer.lower() in seen:
            continue
        pool = {
            w.lower(): w for w in sentences.values() if w.lower() not in line.lower()
        }
        if len(pool) < 3:
            continue
        options = [answer, *rng.sample(list(pool.values()), 3)]
        rng.shuffle(options)
        seen.add(answer.lower())
        quiz.append(
            dict(
                question="Complete the passage: " + line.replace(answer, "____", 1),
                options=options,
                correct_answer=answer,
                explanation=line,
            )
        )
        if len(quiz) == 5:
            break
    return quiz

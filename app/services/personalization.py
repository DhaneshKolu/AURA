"""Explicit, task-specific memory requests. Never inject an entire profile."""

import re

from app.services.knowledge_evolution import claim

LANGUAGES = re.compile(
    r"\b(?:java|python|go|golang|rust|kotlin|javascript|typescript|c|ruby|swift|scala|php|sql)\b",
    re.I,
)
STYLE = re.compile(
    r"\b(?:brief|short|concise|detailed|examples?|step.by.step|bullet points?|simple|diagrams?)\b",
    re.I,
)


def opt_out(query):
    return bool(
        re.search(
            r"\b(?:without (?:using )?(?:my )?(?:personalization|memor(?:y|ies)|preferences)|documents? only|(?:ignore|do not use|don.t use) my (?:saved |personal )?(?:context|profile|preferences|memor(?:y|ies)))\b",
            query,
            re.I,
        )
    )


def task_filter(query):
    query = query.casefold()
    if opt_out(query):
        return None
    if not re.search(
        r"\b(?:explain|teach|show|solve|describe|compare|write|adapt|relate|illustrate|using|based on)\b",
        query,
    ):
        return None
    for pattern, key in (
        (
            r"my (?:preferred|favorite|usual) (?:programming |coding )?language",
            "language",
        ),
        (
            r"my (?:preferred |usual )?(?:learning style|style|preferences|format)",
            "style",
        ),
        (r"my (?:current )?(?:study |career )?goals?", "goal"),
        (r"my (?:current )?projects?", "project"),
        (r"my (?:existing )?(?:knowledge|skills?|experience|level)", "skill"),
    ):
        if re.search(r"\b(?:" + pattern + r")\b", query):
            return key
    return None


CATEGORIES = {
    "language": "PREFERENCE",
    "style": "PREFERENCE",
    "goal": "GOAL",
    "skill": "SKILL",
    "project": "PROJECT",
    "location": "FACT",
    "occupation": "FACT",
}


def suitable(key, memory):
    text = memory.content
    if re.search(
        r"\b(?:might|maybe|possibly|perhaps|no longer|not sure|if|considering)\b",
        text,
        re.I,
    ):
        return False
    if key in ("location", "occupation"):
        fact = claim("FACT", text)
        return fact is not None and fact.field == key
    if key == "language":
        return bool(
            re.match(r"i (?:now )?prefer ", text, re.I)
            and LANGUAGES.search(text.split(" for ")[0])
        )
    if key == "style":
        return bool(STYLE.search(text))
    if key == "goal":
        return not re.search(r"\b(?:achieved|dropped|abandoned)\b", text, re.I)
    if key == "project":
        return not re.search(r"\b(?:completed|finished)\b", text, re.I)
    return key == "skill"

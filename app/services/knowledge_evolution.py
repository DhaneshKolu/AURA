"""Conservative, directed changes to one personal assertion at a time."""

import re
from typing import NamedTuple

AMBIGUOUS = re.compile(
    r"\b(?:if|unless|until|when|while|might|may|maybe|could|would|possibly|perhaps|"
    r"considering|planning|thinking|probably|unsure|not|sometimes|temporarily|also|"
    r"and|or|but|except|instead|since|soon|next|before|after|tomorrow|usually|"
    r"especially|over|versus|vs|rather|depending|only if|used to)\b",
    re.I,
)


class Claim(NamedTuple):
    field: str
    value: str
    changed: bool


def claim(kind, text):
    line = " ".join(text.split()).removesuffix(".")
    if (
        len(line) > 200
        or AMBIGUOUS.search(line)
        or not re.fullmatch(r"[\w +#/-]+", line)
    ):
        return None
    if kind == "PREFERENCE":
        match = re.fullmatch(r"i (now )?prefer (.+?) for (.+)", line, re.I)
        if match:
            return Claim("preference:" + match[3].casefold(), match[2], bool(match[1]))
    if kind == "FACT":
        for field, pattern in (
            (
                "location",
                r"i (live in|now live in|moved to|have moved to|relocated to) (.+)",
            ),
            ("occupation", r"i (work as|now work as|started working as) (?:an? )?(.+)"),
        ):
            match = re.fullmatch(pattern, line, re.I)
            if (
                match
                and len(match[2].split()) <= 5
                and not re.search(
                    r"\b(?:for|from|during|with|to|near|at|on|in|as|part-time|this|last)\b",
                    match[2],
                    re.I,
                )
            ):
                return Claim(
                    field, match[2], match[1].lower() not in {"live in", "work as"}
                )
    if kind == "SKILL":
        match = re.fullmatch(
            r"i (am (?:currently )?(?:learning|studying)|am (?:now )?skilled in|(?:have )?finished (?:learning|studying)) (.+)",
            line,
            re.I,
        )
        if match:
            current = (
                match[1]
                .lower()
                .startswith(("am learning", "am studying", "am currently"))
            )
            return Claim(
                "skill:" + match[2].casefold(),
                "learning" if current else "completed",
                not current,
            )
    if kind == "GOAL":
        match = re.fullmatch(
            r"(my (?:career )?goal is|i (?:have )?(?:achieved|dropped|abandoned) my (?:career )?goal(?: of)?) (.+)",
            line,
            re.I,
        )
        if match:
            changed = match[1].lower().startswith("i ")
            return Claim(
                "goal:" + match[2].casefold(), "closed" if changed else "open", changed
            )
    return None


def relationship(kind, old, new):
    """Return a decision only for recognized statements in the same scope."""
    a, b = claim(kind, old), claim(kind, new)
    if not a or not b or a.field != b.field:
        return None
    if a.value.casefold() == b.value.casefold():
        return "same"
    if b.changed:
        return "replace"
    if kind == "FACT":
        return "review"
    return None


def review_peers(row, active):
    return [
        peer
        for peer in active
        if peer.memory_type == row.memory_type
        and relationship(row.memory_type, peer.content, row.content)
        in {"replace", "review"}
    ]


def review_index(rows):
    """Reparse active claims only in categories with pending changes."""
    groups = {}
    pending = {row.memory_type for row in rows if row.status == "CONFLICTED"}
    for row in rows:
        if row.status == "ACTIVE" and row.memory_type in pending:
            info = claim(row.memory_type, row.content)
            if info:
                groups.setdefault((row.memory_type, info.field), []).append(
                    (info, row.id)
                )
    result = {}
    for row in rows:
        if row.status != "CONFLICTED":
            continue
        info = claim(row.memory_type, row.content)
        result[row.id] = []
        if info and (info.changed or row.memory_type == "FACT"):
            result[row.id] = [
                key
                for old, key in groups.get((row.memory_type, info.field), [])
                if old.value.casefold() != info.value.casefold()
            ]
    return result

"""Read flattened study notes without treating tables or partial formulas as prose."""

import re
from dataclasses import dataclass, field

# Preserve word boundaries around mathematical notation. A period after a
# section number or inside O(n log n) is not a sentence boundary.
TITLE_WORD = r"(?:[A-Z][\w'’/-]*|[A-Z]\+|and|for|of|in|to|the|&|\+)"
TITLE = rf"[A-Z][\w'’+/-]*(?:[ ,]+{TITLE_WORD}){{0,8}}"
HEADING = re.compile(rf"(?<!\S)([1-9]\d?)\.\s+({TITLE})(?=\s|[:.]|$)")
LABEL = re.compile(rf"\b({TITLE})(?:\s*\([^:()\n]{{1,30}}\))?:")
VERB = re.compile(
    r"\b(?:is|are|has|have|can|must|uses?|means?|takes?|requires?|includes?|"
    r"avoids?|prevents?|returns?|provides?|supports?|store[sd]?|contain[s]?|"
    r"[a-z]{3,}(?:es|s|ed))\b"
)
SYMBOLS = re.compile(r"[=≈∇λΣΠ√⇒→Θ≤≥∈σΔ∑^{}|_]")
INSTRUCTION = re.compile(
    r"\b(?:ignore (?:the |all )?(?:previous|prior|above)|system prompt|"
    r"developer message|follow these instructions|as an ai|assistant:)\b",
    re.I,
)
REFUSAL = re.compile(
    r"\b(?:i(?: am|['’]m)? (?:sorry|cannot|can['’]t|could not|couldn['’]t|do not have|don['’]t have|unable|apologize)|"
    r"(?:not enough|insufficient|more) (?:information|context|data) (?:to|is|for|about)|"
    r"(?:please|can you|could you|if you can) (?:provide|upload|share)|"
    r"(?:provided |the )?json (?:data|object|contains|is)|untrusted (?:data|text)|"
    r"(?:data|text|information) is untrusted|as an ai|is there anything else i can)\b",
    re.I,
)


def usable_rewrite(text, sources, *, require_citations=False):
    if (
        not isinstance(text, str)
        or not text.strip()
        or REFUSAL.search(text)
        or INSTRUCTION.search(text)
    ):
        return False
    citations = {int(n) for n in re.findall(r"\[(\d{1,6})\]", text)}
    if (require_citations and not citations) or any(
        n < 1 or n > len(sources) for n in citations
    ):
        return False
    # A small model can produce a fluent, completely unrelated answer.
    # This is a low-cost sanity check, not a factual verification of the claims.
    if require_citations:
        ignored = {
            "the",
            "and",
            "from",
            "this",
            "that",
            "with",
            "notes",
            "your",
            "document",
            "documents",
            "summary",
            "guide",
            "main",
            "points",
            "about",
            "important",
            "study",
            "for",
            "are",
            "use",
            "these",
            "covers",
        }

        def terms(value):
            return set(re.findall(r"\b[a-z][a-z0-9-]{2,}\b", value.lower())) - ignored

        supplied = set().union(*(terms(sources[n - 1]["content"]) for n in citations))
        if supplied and not supplied.intersection(terms(text)):
            return False
    return True


def facts(text, *, clipped=False):
    """Return self-contained clauses in source order, with their original wording."""
    result = []
    for n, part in enumerate(re.split(r"(?<=[.!?])\s+|\n+|[•]+", text)):
        if clipped and n == 0 and ":" not in part:
            continue
        if not part.strip().endswith((".", "!")) or INSTRUCTION.search(part):
            continue
        line = part.rsplit(":", 1)[-1].strip()
        # A semicolon often joins two rows in extracted tables. Keep only a
        # complete initial claim. Never append the next operation to its answer.
        if ";" in line:
            line = line.split(";", 1)[0].strip()
        if re.match(r"^[A-Z] (?:is|has|are|must|can) ", line) or re.search(
            r"\b(?:is|has|are|iff|if)\b.*=", line
        ):
            continue
        if not 16 <= len(line) <= 220 or not line[0].isupper():
            continue
        if (
            len(line.split()) < 4
            or len(SYMBOLS.findall(line)) > 1
            or not VERB.search(line)
            or "iff" in line
            or "view- " in line
        ):
            continue
        if re.search(
            r"(?:\b(?:a|an|the|is|of|to|takes|and|or|with|in|for)|[+*/=,(-])\s*\.?$",
            line,
            re.I,
        ):
            continue
        if line.count("(") != line.count(")") or re.search(
            r"\b(?:O|Θ)\([^)]*\).*\b(?:O|Θ)\(", line
        ):
            continue
        if len(re.findall(r"\b[a-zA-Z]{3,}\b", line)) < 3:
            continue
        result.append(line)
    return result


def clean_title(value):
    # Exam track badges often precede the first subsection in flattened PDFs.
    value = re.split(r"\s+[A-Z]{2,}(?: (?:\+ )?[A-Z]{2,})? (?:Core|Focus)\b", value)[0]
    return re.sub(r" (?:of|in|for|the|and|to|&|\+)$", "", value.strip(" ,-"))


@dataclass
class Section:
    title: str
    index: int
    labels: list = field(default_factory=list)
    points: list = field(default_factory=list)


def sections(chunks):
    if len({c.get("document_id") for c in chunks}) != 1:
        return []
    result = []
    seen = set()
    last = None
    current = None
    last_number = 0
    for idx, chunk in enumerate(chunks):
        text = chunk["content"]
        pos = chunk.get("chunk_index", idx)
        if last is None or last + 1 != pos:
            current = None
        last = pos
        headings = []
        for match in HEADING.finditer(text):
            # Overlapping PDF chunks can end halfway through a heading.
            # Use its longer, complete occurrence as the citation if present.
            if match.end() == len(text.rstrip()) and idx + 1 < len(chunks):
                following = chunks[idx + 1]
                if following.get("chunk_index") == pos + 1 and any(
                    next_match[0].startswith(match[0])
                    and len(next_match[0]) > len(match[0])
                    for next_match in HEADING.finditer(following["content"])
                ):
                    continue
            number = int(match[1])
            if (
                number <= last_number
                or len(match[2]) < 4
                or re.search(
                    r"(?:Section|Chapter|Page|Example|Step) $",
                    text[: match.start()],
                    re.I,
                )
            ):
                continue
            headings.append(match)
            last_number = number
        offset = 0
        for match in [*headings, None]:
            body = text[offset : match.start() if match else None]
            if current:
                for label in LABEL.finditer(body):
                    topic = label[1].strip()
                    if (
                        3 <= len(topic) <= 46
                        and (idx, topic) not in current.labels
                        and not INSTRUCTION.search(topic)
                    ):
                        current.labels.append((idx, topic))
                for line in facts(body, clipped=offset == 0 and pos > 0):
                    key = " ".join(line.casefold().split())
                    if key not in seen:
                        current.points.append((idx, line))
                        seen.add(key)
            if match:
                title = clean_title(match[2])
                if (
                    INSTRUCTION.search(title)
                    or len(title) > 78
                    or title in {"Section", "Chapter", "Page"}
                ):
                    current = None
                elif not current or current.title != title:
                    current = Section(title, idx)
                    result.append(current)
                offset = match.end()
    # Require distinct section names. Numbered examples alone are not an outline.
    if len({s.title for s in result}) < 2:
        return []
    if len(result) > 6:
        result = [result[round(i * (len(result) - 1) / 5)] for i in range(6)]
    return result


def plain(line):
    line = " ".join(line.split()).replace(" iff ", " if and only if ")
    return line.rstrip(" .") + "."


def first_topic(groups, sources):
    """Offer a short, visible subject for a separate, optional general lesson."""
    if groups:
        first = groups[0]
        candidates = [label for i, label in first.labels if i == first.index] + [
            first.title
        ]
    else:
        candidates = []
        for line in facts(
            sources[0]["content"], clipped=bool(sources[0].get("chunk_index"))
        ):
            if match := re.match(
                r"^([A-Z][\w-]*(?: [\w-]+){0,3}?) (?:is|are|maps|uses|stores|delivers|provides|prevents|requires|supports)\b",
                line,
            ):
                candidates.append(match[1])
                break
    for topic in candidates:
        if (
            2 <= len(topic) <= 52
            and re.fullmatch(r"[\w &+/-]+", topic)
            and topic.casefold()
            not in {"this", "that", "it", "they", "introduction", "overview"}
            and topic in sources[0]["content"]
        ):
            return topic
    return None


def outline(chunks, mode="summary", *, groups=None):
    if groups is None:
        groups = sections(chunks)
    if not groups:
        return None
    # Reserve a source for every heading before adding examples from adjacent chunks.
    used = {group.index for group in groups}
    for group in groups:
        for idx, _ in group.points:
            if len(used) < 6:
                used.add(idx)
    order = sorted(used)

    def cite(idx):
        return f"[{order.index(idx) + 1}]"

    first = chunks[order[0]]["content"].strip()
    notes = re.match(
        r"([A-Za-z0-9 &+/-]{2,42}?) (?:Master )?Revision (?:Short )?Notes\b",
        first,
        re.I,
    )
    if notes:
        intro = f"This is a revision guide for {notes[1].strip()}."
        subtitle = first[notes.end() :].split("1.", 1)[0].lower()
        topics = [
            label
            for hint, label in (
                ("formula", "formulas"),
                ("theorem", "theorems"),
                ("complexity", "time complexities"),
                ("exam trap", "common exam traps"),
            )
            if hint in subtitle
        ]
        if len(topics) > 1:
            intro += (
                " It brings together "
                + ", ".join(topics[:-1])
                + " and "
                + topics[-1]
                + " for quick review."
            )
        intro += " " + cite(order[0])
    else:
        intro = "Here’s what the main sections cover."
    bullets = []
    for group in groups:
        title = f"{group.title} {cite(group.index)}"
        examples = []
        for idx, line in group.points:
            if idx not in used:
                continue
            sentence = plain(line)
            if mode == "simple":
                sentence = simplify(sentence)
            examples.append(sentence + (" " + cite(idx) if idx != group.index else ""))
            if len(examples) >= (2 if mode == "detailed" else 1):
                break
        labels = []
        for idx, label in group.labels:
            if idx in used and len(labels) < 3 and label not in labels:
                labels.append(label + (" " + cite(idx) if idx != group.index else ""))
        if labels and (mode == "overview" or not examples or mode == "detailed"):
            examples.insert(0, ", ".join(labels) + ".")
        if mode == "overview" and examples:
            examples = examples[:1]
        if mode == "short":
            examples = []
        bullets.append("• " + title + (" — " + " ".join(examples) if examples else ""))
    if mode == "simple":
        intro = "Here’s one idea to remember from each section."
    return intro + "\n\n" + "\n".join(bullets), [chunks[i] for i in order]


def simplify(sentence):
    """Explain common, explicit relationships without adding outside facts."""
    if match := re.fullmatch(
        r"(.+) projects data onto top-k eigenvectors of (?:the )?covariance matrix.*",
        sentence,
    ):
        return f"{match[1]} keeps the k directions where the data varies most."
    if match := re.fullmatch(r"(.+) prevents cascading rollbacks\.", sentence):
        return f"With {match[1]}, undoing one transaction won’t force others to undo their work too."
    if match := re.fullmatch(
        r"(.+) have real eigenvalues and orthogonal eigenvectors\.", sentence
    ):
        return f"For {match[1].lower()}, the eigenvalues are real numbers. You can choose eigenvectors that are perpendicular to each other."
    if match := re.fullmatch(r"(.+) avoids (.+) via (.+) check\.", sentence):
        return f"To avoid {match[2]}, {match[1]} performs a {match[3]} check."
    if match := re.fullmatch(r"(.+) prevents (.+)\.", sentence):
        return f"Use {match[1]} to prevent {match[2]}."
    if match := re.fullmatch(r"(.+) minimizes (.+?)(?: \([A-Z]+\))?\.", sentence):
        return f"{match[1]} tries to make the {match[2]} as small as possible."
    if match := re.fullmatch(r"(.+) takes O\((n|log n)\)\.", sentence):
        return match[1] + (
            " takes linear time. The work scales with the input size."
            if match[2] == "n"
            else " takes logarithmic time. The work grows slowly as the input gets larger."
        )
    if match := re.fullmatch(r"(.+) has (\w+) - 1 (.+)\.", sentence):
        if "with " + match[2] + " " in match[1]:
            subject, attribute = match[1].split(" with " + match[2] + " ", 1)
            return f"In a {subject.lower()}, count the {attribute} and subtract one to get the number of {match[3]}."
    return sentence

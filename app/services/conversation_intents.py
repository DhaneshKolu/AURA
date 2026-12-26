"""Small talk and whole-document intents that do not require vector search."""

import re

HELLO = r"(?:hi|hey|hello|good (?:morning|afternoon|evening))(?: there| aura)?"
WORD = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*"
INTRODUCTION = re.compile(
    rf"(?:{HELLO}[,! .]+)?(?:my name is|my name['’]s|call me) ({WORD}(?: {WORD}){{0,3}})[.!]*",
    re.I,
)
NAME_STOP = set(
    "and or but can could tell please help explain show is not if actually maybe in for "
    "from studying learning with remember what how my i you now summarize quiz later tomorrow back at after when on in a an to".split()
)


def introduction(text):
    """Only explicit standalone disclosures, never infer identity from a greeting."""
    match = INTRODUCTION.fullmatch(" ".join(text.split()))
    if not match or len(match[1]) > 70:
        return None
    words = match[1].split()
    if any(w.casefold() in NAME_STOP for w in words):
        return None
    return " ".join(w.title() if w.islower() else w for w in words)


def small_talk(text):
    query = " ".join(text.casefold().split()).rstrip("!?.")
    if re.fullmatch(HELLO, query):
        return "Hi! What would you like to work on today?"
    if query in {
        "thanks",
        "thank you",
        "thanks a lot",
        "thank you so much",
        "thank you aura",
    }:
        return "You're welcome!"
    if query in {
        "help",
        "what can you do",
        "how can you help me",
        "what can i ask you",
    }:
        return (
            "Ask me about any topic, even without a file. Try “Explain gravity with an example.” "
            "With a file, choose Start here for the main topics, then ask for a simpler explanation "
            "or a quiz. General chat skips files and saved memories."
        )
    if query in {"bye", "goodbye", "see you", "good night"}:
        return "See you next time!"
    if re.fullmatch(rf"(?:{HELLO}[, ]+)?how are you", query):
        return "I'm ready to help. What are you studying today?"
    return None


FILE = r"(?:(?:this|that|the|my|these|our|all my) )?(?:(?:uploaded|attached|selected) )?(?:pdfs?|docs?|documents?|files?|notes?|slides?|papers?)"
OVERVIEW = re.compile(
    rf"(?:(?:can|could|would) you )?(?:please )?(?:tell me )?(?:"
    rf"what(?:'s| is| are| does| do)? (?:in |inside )?{FILE}(?: (?:says?|saying|talks?|talking|speaks?|covers?|contains?|discusses?|tells? us|is|are))?(?: about| mainly about| all about)?"
    rf"|what (?:is|are) (?:the )?(?:main (?:ideas?|topics?|points?)|key (?:topics?|points?)|contents?|purpose|gist|subject) (?:in|of) {FILE}"
    rf"|what (?:topics?|subjects?) are covered in {FILE}"
    rf"|what (?:topics?|subjects?) (?:does|do) {FILE} (?:cover|discuss|include)"
    rf"|(?:describe|explain|tell me about|walk me through) {FILE}(?: in (?:simple (?:terms|words)|detail))?"
    rf"|(?:give me |provide |show me )?(?:an? )?(?:brief |quick |short )?(?:overview|outline|synopsis|gist)(?: of| for)? {FILE}"
    rf")(?: please)?[.!?]*",
    re.I,
)
SUMMARY = re.compile(
    rf"(?:(?:can|could|would) you )?(?:please )?(?:(?:give|write|make|create|provide|show)(?: me)? (?:a |an )?)?"
    rf"(?:(?:ai|quick|detailed|brief|short|full|simple) )?(?:summary(?: of| for)?|summari[sz]e) (?:{FILE}|it|this|everything)"
    rf"(?: in (?:simple (?:terms|words)|detail|brief|your own words)| please)?[.!?]*",
    re.I,
)


# Treat a file as the object of an overview request only when no subject
# remains. "Say about the document" and "say about TCP in the document"
# need different tools. The same check works for polite or informal phrasing.
FILE_NOUN = re.compile(
    r"\b(?:pdfs?|docs?|documents?|files?|notes?|slides?|papers?)\b", re.I
)
OVERVIEW_WORDS = set(
    "a an about all and are attached basic brief briefly can content contents contains "
    "could cover covers describe discuss discusses do does explain few file for from give "
    "hello help here hey hi i idea ideas in info information inside is it its just key learn learning "
    "know like main mainly me my of on our overview please points read selected short details regarding "
    "say says saying show some something subject talk talks tell tells that the theme "
    "these this through to topic topics u understand uploaded us walk want what what's "
    "words would written you".split()
)
OVERVIEW_ACTIONS = set(
    "say says saying tell tells talk talks what what's explain overview describe discuss "
    "brief contents topics understand know learn information info details".split()
)
BEGINNER = re.compile(
    rf"(?:(?:can|could|would) (?:you|u) )?(?:please )?"
    rf"(?P<disclosure>(?:i (?:know nothing|don'?t know anything|have no idea)(?: about (?:this|it|{FILE}))?"
    rf"|i(?:'m| am) (?:a (?:complete )?beginner|new to (?:this|{FILE})))[,. ]*)?"
    rf"(?P<request>where (?:do|should|can) i (?:start|begin)(?: (?:with|in) (?:this|{FILE}))?"
    rf"|(?:help me |let'?s )?(?:get started|start (?:here|from (?:scratch|zero|the basics)))"
    rf"|(?:walk me through|explain|teach me) (?:this|it|{FILE}) (?:from (?:scratch|zero|the basics)|like i'?m (?:five|5|a beginner))"
    rf"|what should i (?:study|read|learn) first(?: in {FILE})?)?[.!?]*",
    re.I,
)


# The requested format and its subject are independent. A generic outline
# samples the file, while a named one still has to retrieve its own evidence.
_OUTLINE_COMMAND = re.compile(
    r"(?:(?:can|could|would|will) (?:you|u) )?(?:please )?"
    r"(?:(?:make|create|give|show|write|prepare|provide|generate|draft)(?: me)? )?"
    r"(?:an? |the )?(?:(?:short|quick|brief|concise|simple|detailed) )?"
    r"(?:outline|overview|recap|synopsis|summary)"
    r"(?: (?P<subject>.+))?",
    re.I,
)
_OUTLINE_SCOPE = re.compile(rf"(?:^| )(?:in|from|of|using) (?:here|{FILE})$", re.I)
_OUTLINE_WORDS = frozenset(
    "a all an big central core essential everything here highlights ideas important "
    "in it key main material of points takeaways the themes these this topics whole".split()
)


def outline_subject(query):
    """Return None for other tasks, an empty string for the file, or a topic."""
    text = " ".join(query.split()).rstrip(".!?")
    match = _OUTLINE_COMMAND.fullmatch(text)
    if not match:
        return None
    subject = re.sub(r" please$", "", match["subject"] or "", flags=re.I)
    subject = re.sub(r"^(?:of|for|on|about|from|covering) ", "", subject, flags=re.I)
    subject = _OUTLINE_SCOPE.sub("", subject)
    # Keep only the subject of "the key points about TCP". Preserve compound
    # subjects such as "congestion control in TCP" for semantic retrieval.
    parts = re.split(r" (?:about|on|in|of) ", subject, maxsplit=1, flags=re.I)
    if len(parts) == 2 and set(parts[0].casefold().split()) <= _OUTLINE_WORDS:
        subject = parts[1]
    if (
        re.fullmatch(FILE, subject, re.I)
        or set(subject.casefold().split()) <= _OUTLINE_WORDS
    ):
        return ""
    return subject


def broad_overview(question):
    if (
        len(question) > 180
        or not FILE_NOUN.search(question)
        or re.search(
            r"\b(?:a|an) (?:pdf|doc|document|file|note|paper|slide)\b", question, re.I
        )
    ):
        return False
    words = set(
        FILE_NOUN.sub("file", question.casefold())
        .strip("?.!")
        .replace(",", " ")
        .split()
    )
    return bool(words & OVERVIEW_ACTIONS) and words <= OVERVIEW_WORDS


def document_intent(query):
    question = " ".join(query.replace("’", "'").split())
    question = re.sub(r"\bdocumnet\b", "document", question, flags=re.I)
    question = re.sub(r"\b(?:pls|plz)\b", "please", question, flags=re.I)
    if re.fullmatch(
        r"what (?:is|are) (?:pdfs?|files?|documents?|papers?)[.!?]*", question, re.I
    ):
        return None
    start = BEGINNER.fullmatch(question)
    if start and (start["disclosure"] or start["request"]):
        return "beginner"
    if (
        broad_overview(question)
        or OVERVIEW.fullmatch(question)
        or re.fullmatch(
            r"(?:what(?:'s| is) (?:this|it) (?:all )?about|what does (?:this|it) cover|"
            r"what(?:'s| is) in (?:this|the) (?:pdf|file|document))[.!?]*",
            question,
            re.I,
        )
    ):
        return "overview"
    if SUMMARY.fullmatch(question) or outline_subject(question) == "":
        return "summary"
    return None


# Resolve a request by what remains after removing the teaching instructions.
# A named topic (including a number, technical symbol or acronym) must still
# go through topical retrieval. Never turn "deep learning" into a follow-up.
_TEACH = set(
    "explain explanation expand unpack elaborate teach describe clarify "
    "walk break dive dig go help tell show discuss understand cover explore "
    "give want need".split()
)
_DEPTH = set(
    "deeper deeply depth detail detailed details further elaborate expand unpack "
    "thoroughly step steps examples example breakdown more "
    "deep dive clarification properly".split()
)
_REFERENTS = set(
    "this these it its that those them everything things stuff concepts concept ideas "
    "points parts topics sections subject material content contents what above previous "
    "last answer explanation response overview summary information formulas examples "
    "here there mentioned covered discussed".split()
)
_FILLER = set(
    "a an the i me my we our us you u can could would will please pls plz kindly "
    "hey again just now still also really little bit some somewhat slightly much even "
    "lot more few all each by one for about on of with through into in to from and "
    "down how why is are do does work works like simple terms words real life practical "
    "using out take make your as well way slowly".split()
)


def lesson_request(text):
    """Detect a request for depth without guessing its subject."""
    if len(text) > 320:
        return False
    words = set(
        re.findall(
            r"[\w+#/-]+", FILE_NOUN.sub("material", text.casefold()).replace("-", " ")
        )
    )
    if not words or words - _TEACH - _DEPTH - _REFERENTS - _FILLER:
        return False
    depth = words & _DEPTH
    if not depth:
        return not FILE_NOUN.search(text) and bool(
            words
            & {"explain", "teach", "clarify", "describe", "understand", "walk", "break"}
            and words & _REFERENTS
        )
    return bool(
        words & _TEACH or words & _REFERENTS or depth - {"more", "step", "steps"}
    )


TOPIC = re.compile(
    rf"(?:(?:can|could) you )?(?:please )?(?:what (?:does|do) {FILE} (?:say|explain|mention) about|"
    rf"what (?:is|are)|what's|explain|define|tell me about) "
    r"([\w][\w+’'./-]*(?: [\w][\w+’'./-]*){0,5}?)[?!.]*",
    re.I,
)


def literal_topic(query):
    """Only short, explicitly named subjects are useful on an empty vector hit."""
    question = " ".join(query.split())
    question = re.sub(
        r"^(?:(?:can|could|would) (?:you|u) )?(?:please )?"
        r"(?:(?:go|dig|dive) (?:a little )?deeper (?:into|on)|elaborate on|expand on|explain) ",
        "Explain ",
        question,
        flags=re.I,
    )
    question = re.sub(
        r" (?:in (?:more )?(?:depth|detail)|(?:more |somewhat )?(?:deeply|deeper)|step by step)[.?!]*$",
        "",
        question,
        flags=re.I,
    )
    match = TOPIC.fullmatch(question)
    if match:
        topic = match[1].rstrip(".")
        if 2 <= len(topic) <= 70 and topic.casefold() not in {
            "this",
            "that",
            "it",
            "me",
            "my",
            "myself",
            "you",
            "the",
            "them",
        }:
            return topic

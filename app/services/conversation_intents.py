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
    if SUMMARY.fullmatch(question):
        return "summary"
    return None


TOPIC = re.compile(
    rf"(?:(?:can|could) you )?(?:please )?(?:what (?:does|do) {FILE} (?:say|explain|mention) about|"
    rf"what (?:is|are)|what's|explain|define|tell me about) "
    r"([\w][\w+’'./-]*(?: [\w][\w+’'./-]*){0,5}?)[?!.]*",
    re.I,
)


def literal_topic(query):
    """Only short, explicitly named subjects are useful on an empty vector hit."""
    match = TOPIC.fullmatch(" ".join(query.split()))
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

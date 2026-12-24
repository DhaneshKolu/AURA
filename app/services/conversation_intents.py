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


def document_intent(query):
    question = " ".join(query.replace("’", "'").split())
    if re.fullmatch(
        r"what (?:is|are) (?:pdfs?|files?|documents?|papers?)[.!?]*", question, re.I
    ):
        return None
    if OVERVIEW.fullmatch(question) or re.fullmatch(
        r"(?:what(?:'s| is) (?:this|it) (?:all )?about|what does (?:this|it) cover|"
        r"what(?:'s| is) in (?:this|the) (?:pdf|file|document))[.!?]*",
        question,
        re.I,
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

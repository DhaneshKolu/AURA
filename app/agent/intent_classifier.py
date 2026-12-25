"""A linear classifier over normalized MiniLM embeddings and learned token features."""

import json
import re
from functools import cache
from math import isfinite, sqrt, sumprod
from pathlib import Path

MODEL = Path(__file__).with_name("intent_weights.json")
ENCODER = "all-MiniLM-L6-v2"
INTENTS = ("overview", "lesson", "compare", "quiz", "flashcards", "follow", "question")
DIMENSIONS = 384
TOKEN_SCALE = 0.7
WEIGHT_SCALE = 100000


def terms(text):
    # Word pairs preserve differences such as "why is" vs "why would".
    words = ["^"] + re.findall("[a-z]+", text[:1200].casefold())
    return set(words[1:]) | {f"{a} {b}" for a, b in zip(words, words[1:])}


def token_features(text, vocabulary):
    present = terms(text)
    mask = [word in present for word in vocabulary]
    scale = TOKEN_SCALE / sqrt(max(1, sum(mask)))
    return [scale if hit else 0.0 for hit in mask]


@cache
def load_weights():
    # Cache model constants only. Never cache queries, files or user vectors.
    data = json.loads(MODEL.read_text(encoding="utf-8"))
    if data["encoder"] != ENCODER or data["version"] != 1:
        raise ValueError("Incompatible intent weights")
    vocabulary = tuple(data["vocabulary"])
    weights = {
        label: tuple(value / WEIGHT_SCALE for value in data["weights"][label])
        for label in INTENTS
    }
    if any(len(w) != DIMENSIONS + len(vocabulary) + 1 for w in weights.values()):
        raise ValueError("Unexpected intent feature dimensions")
    return vocabulary, weights


def scores(text, vector):
    if len(vector) != DIMENSIONS or not all(map(isfinite, vector)):
        raise ValueError("Invalid query embedding")
    vocabulary, weights = load_weights()
    features = [*vector, *token_features(text, vocabulary), 1.0]
    return {label: sumprod(features, row) for label, row in weights.items()}

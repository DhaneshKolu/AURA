"""Offline ridge fit. Only the synthetic training split is used by this module."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np

from app.agent.intent_classifier import (
    DIMENSIONS,
    ENCODER,
    INTENTS,
    MODEL,
    WEIGHT_SCALE,
    terms,
    token_features,
)
from app.services.embedding_service import EmbeddingService

EXAMPLES = Path(__file__).with_name("intent_examples.json")


def fit(encoder):
    groups = json.loads(EXAMPLES.read_text(encoding="utf-8"))
    if set(groups) != set(INTENTS) or not all(groups.values()):
        raise ValueError("Missing or unknown training category")
    texts, labels = zip(
        *((text, i) for i, name in enumerate(INTENTS) for text in groups[name])
    )
    if len({text.casefold().strip() for text in texts}) != len(texts):
        raise ValueError("Duplicate training question")
    counts = Counter(word for text in texts for word in terms(text))
    vocabulary = sorted(word for word, n in counts.items() if n >= 3)
    embeddings = np.asarray(encoder.embed_texts(list(texts)), dtype=np.float64)
    if (
        embeddings.shape != (len(texts), DIMENSIONS)
        or not np.isfinite(embeddings).all()
    ):
        raise ValueError("Invalid training embeddings")
    tokens = [token_features(text, vocabulary) for text in texts]
    features = np.hstack((embeddings, tokens))
    targets = np.eye(len(INTENTS))[list(labels)]
    # Solve the smaller dual system. The intercept is not regularized.
    x = features - features.mean(axis=0)
    y = targets - targets.mean(axis=0)
    weights = x.T @ np.linalg.solve(x @ x.T + 0.8 * np.eye(len(texts)), y)
    bias = targets.mean(axis=0) - features.mean(axis=0) @ weights
    rows = np.rint(np.vstack((weights, bias)).T * WEIGHT_SCALE).astype(int)
    return {
        "version": 1,
        "encoder": ENCODER,
        "training_count": len(texts),
        "vocabulary": vocabulary,
        "weights": dict(zip(INTENTS, rows.tolist(), strict=True)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MODEL)
    args = parser.parse_args()
    if EmbeddingService.MODEL_NAME != ENCODER:
        raise ValueError("Train with the configured MiniLM model")
    data = fit(EmbeddingService())
    args.output.write_text(
        json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    print(
        f"Fitted {len(INTENTS)} intents on {data['training_count']} examples. Wrote {args.output}."
    )


if __name__ == "__main__":
    main()

"""Repeatable, synthetic study workloads. No external models or application data."""

import argparse
import asyncio
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import UTC, datetime, timedelta
from math import ceil, comb
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.auth.jwt import create_access_token
from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.models import User
from app.services.adaptive_memory import select
from evaluation.evaluate_adaptive import evaluate

NOW = datetime(2026, 1, 1, tzinfo=UTC)


def latencies(samples):
    ordered = sorted(samples)
    return {
        "requests": len(samples),
        "p50_ms": round(median(ordered), 2),
        "p95_ms": round(ordered[ceil(len(ordered) * 0.95) - 1], 2),
        "max_ms": round(ordered[-1], 2),
    }


def ranking(size, repeats):
    """Time only the selection pass. Include ineligible records with exact matches."""
    target = size // 2
    records = []
    for i in range(size):
        row = SimpleNamespace(
            id=i,
            user_id=2 if i == 0 else 1,
            content=f"I am learning Topic{target if i in (0, 1) else i}.",
            status="SUPERSEDED" if i == 1 else "ACTIVE",
            memory_type="SKILL",
            created_at=NOW - timedelta(minutes=i),
            last_confirmed_at=None,
            confirmation_count=1,
            importance_score=0.5,
            access_count=0,
        )
        records.append({"memory": row, "score": None})
    samples = []
    for attempt in range(repeats + 1):
        start = perf_counter()
        result = select(
            iter(records),
            user_id=1,
            query=f"What am I learning about Topic{target}?",
            category="SKILL",
            top_k=5,
            now=NOW,
            adaptive=True,
            capacity=100,
            budget=1200,
        )
        elapsed = (perf_counter() - start) * 1000
        if attempt:
            samples.append(elapsed)
        if (
            not result
            or result[0]["id"] != target
            or any(row["id"] in (0, 1) for row in result)
        ):
            raise AssertionError("Wrong owner, stale match or missing target")
    return {
        "candidates": size,
        "capacity": 100,
        "target_at_one": True,
        **latencies(samples),
    }


def workload(count):
    """Run authenticated chat turns and competing updates on isolated databases."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))
    from test_memory_flow import StudyCase

    with ExitStack() as stack:
        case = StudyCase()
        stack.callback(case.doCleanups)
        case.setUp()
        postgres = bool(os.environ.get("AURA_TEST_DATABASE_URL"))
        if not postgres:
            # Concurrent requests must not share SQLite's single in-memory connection.
            directory = stack.enter_context(TemporaryDirectory())
            engine = create_engine("sqlite:///" + str(Path(directory) / "study.db"))
            stack.callback(engine.dispose)
            Base.metadata.create_all(engine)
            sessions = sessionmaker(engine, autoflush=False)
            with sessions.begin() as db:
                db.add_all(
                    [
                        User(email=f"student{i}@example.org", password_hash="unused")
                        for i in (1, 2)
                    ]
                )

            def override():
                with sessions() as db:
                    yield db

            stack.enter_context(
                patch.dict(app.dependency_overrides, {get_db: override})
            )
        client = case.client
        with (case.sessions if postgres else sessions).begin() as db:
            headers = {
                i: {"Authorization": "Bearer " + create_access_token(db, i)}
                for i in (1, 2)
            }
        for owner in (1, 2):
            r = client.post(
                "goals",
                json={"title": f"Subject {owner}", "days": 7},
                headers=headers[owner],
            )
            r.raise_for_status()
            if owner == 1:
                first = r.json()

        def read(i):
            owner = i % 2 + 1
            start = perf_counter()
            resp = client.post(
                "chat",
                json={"question": "What should I study today?"},
                headers=headers[owner],
            )
            elapsed = (perf_counter() - start) * 1000
            resp.raise_for_status()
            answer = resp.json()["answer"]
            if f"Subject {owner}" not in answer or f"Subject {3 - owner}" in answer:
                raise AssertionError("Incorrect account scope")
            return elapsed

        rows = []
        for workers in [1, 4, 8]:
            with ThreadPoolExecutor(max_workers=workers) as executor:
                list(executor.map(read, range(workers)))
                start = perf_counter()
                samples = list(executor.map(read, range(count)))
                rows.append(
                    {
                        "clients": workers,
                        "requests_per_second": round(
                            count / (perf_counter() - start), 2
                        ),
                        **latencies(samples),
                    }
                )

        def compete(i):
            return client.patch(
                f"goals/{first['id']}",
                json={
                    "version": first["version"],
                    "action": "done",
                    "session_id": i + 1,
                },
                headers=headers[1],
            ).status_code

        with ThreadPoolExecutor(max_workers=4) as executor:
            outcomes = sorted(executor.map(compete, range(4)))
        if outcomes != [200, 409, 409, 409]:
            raise AssertionError(outcomes)
        case.generate.assert_not_called()
        case.delay.assert_not_called()
        return {
            "database": "PostgreSQL" if postgres else "SQLite",
            "chat": rows,
            "concurrent_edits": outcomes,
        }


def compare(report):
    """Compare identical cases. Use a two-sided exact sign test on non-ties."""
    before, after = (report[key]["cases"] for key in ("baseline", "adaptive"))
    wins = losses = ties = 0
    regressions = []
    for a, b in zip(before, after, strict=True):
        if any(a[k] != b[k] for k in ("question", "expected_ids", "k")):
            raise ValueError("Comparison needs paired questions")
        key = "recall_at_k" if a["expected_ids"] else "empty_correct"
        delta = b[key] - a[key]
        if delta > 0:
            wins += 1
        elif delta < 0:
            losses += 1
            regressions.append(a["question"])
        else:
            ties += 1
    n = wins + losses
    p = min(1.0, 2 * sum(comb(n, i) for i in range(min(wins, losses) + 1)) / 2**n)
    return dict(
        wins=wins,
        losses=losses,
        ties=ties,
        sign_test_p=round(p, 5),
        regressions=regressions,
        **{k: report[k]["summary"] for k in ("baseline", "adaptive")},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--quick", action="store_true", help="Small smoke run for development"
    )
    args = parser.parse_args()
    result = {
        "mode": "isolated TestClient, synthetic memory and lexical fixtures, no model inference",
        "selection": [
            ranking(size, 3 if args.quick else 20)
            for size in ([1000] if args.quick else [1000, 10000, 100000])
        ],
        "load": workload(12 if args.quick else 100),
        "paired_recall": compare(asyncio.run(evaluate(False))),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

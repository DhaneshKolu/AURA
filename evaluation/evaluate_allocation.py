"""Compare fixed and dynamic budgets with the same ranked synthetic records."""

import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter
from types import SimpleNamespace

from app.services.adaptive_memory import select
from app.services.context_service import ContextService
from app.services.memory_allocation import allocate

PROFILES = {
    "light": (4, 30, 2, 0, 0, 0),
    "regular": (60, 200, 20, 20, 10, 0),
    "heavy": (200, 600, 80, 70, 30, 0),
}
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def benchmark():
    report = []
    for name, features in PROFILES.items():
        limits = allocate(*features)
        for size in (100, 1000):
            records = [
                dict(
                    memory=SimpleNamespace(
                        id=i,
                        user_id=1,
                        status="ACTIVE",
                        memory_type="SKILL",
                        content=f"I am learning Topic{i} for project {i}.",
                        importance_score=0.5,
                        created_at=NOW,
                        last_confirmed_at=None,
                        confirmation_count=1,
                        access_count=0,
                    ),
                    score=None,
                )
                for i in range(size)
            ]
            for mode in ("fixed", "dynamic"):
                timing = []
                for i in range(21):
                    start = perf_counter()
                    cap, k, budget = (
                        (500, 5, 1200)
                        if mode == "fixed"
                        else (
                            limits["capacity"],
                            limits["depth"],
                            limits["context_chars"],
                        )
                    )
                    rows = select(
                        records,
                        user_id=1,
                        query="What am I learning about Topic1?",
                        category="SKILL",
                        now=NOW,
                        adaptive=True,
                        capacity=cap,
                        top_k=k,
                        budget=budget,
                    )
                    if i:
                        timing.append((perf_counter() - start) * 1000)
                report.append(
                    dict(
                        profile=name,
                        mode=mode,
                        candidates=size,
                        capacity=cap,
                        returned=len(rows),
                        target_at_one=rows[0]["id"] == 1,
                        chars=len(ContextService().build_context(memories=rows)),
                        median_selection_ms=round(median(timing), 3),
                    )
                )
    return report


if __name__ == "__main__":
    data = benchmark()
    print(*data, sep="\n")
    Path(__file__).with_name("results").joinpath("allocation.json").write_text(
        json.dumps(data, indent=2) + "\n", encoding="utf8"
    )

import json
import time
import platform
import random

from collections import defaultdict
from statistics import mean, median, stdev
from pathlib import Path

from evaluation.consolidation_dataset import (
    DATASET,
    build_memories,
    validate_dataset,
)

from evaluation.evaluate_consolidation import (
    evaluate_case,
    calculate_classification_metrics,
)

from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService,
)

from app.services.memory_consolidation_generation_service import (
    MemoryConsolidationGenerationService,
)


USER_ID = 1

WARMUP_ITERATIONS = 5

BENCHMARK_ITERATIONS = 100

RANDOM_SEED = 42

RESULTS_DIR = Path(__file__).resolve().parent / "results"


# =============================================
# STATISTICAL UTILITIES
# =============================================

def percentile(values, p):

    ordered = sorted(values)

    position = (len(ordered) - 1) * p / 100

    lower = int(position)

    upper = min(lower + 1, len(ordered) - 1)

    fraction = position - lower

    return (
        ordered[lower]
        + fraction * (
            ordered[upper] - ordered[lower]
        )
    )


def summarize(values):

    if not values:

        return None

    return {
        "samples": len(values),
        "mean": round(mean(values), 6),
        "median": round(median(values), 6),
        "standard_deviation": round(
            stdev(values) if len(values) > 1 else 0,
            6,
        ),
        "minimum": round(min(values), 6),
        "maximum": round(max(values), 6),
        "p95": round(percentile(values, 95), 6),
        "p99": round(percentile(values, 99), 6),
    }


# =============================================
# 1. ABLATION STUDY
# =============================================

def evaluate_eligibility_only(case):

    memories = build_memories(case)

    eligibility = (
        MemoryConsolidationEligibilityService
        .evaluate(
            user_id=USER_ID,
            memories=memories,
        )
    )

    return {
        "case_id": case["id"],
        "expected": case["expected"],
        "predicted": (
            "ACCEPT"
            if eligibility["eligible"]
            else "REJECT"
        ),
        "reason": eligibility["reason"],
    }


def evaluate_without_validation(case):

    memories = build_memories(case)

    generated = (
        MemoryConsolidationGenerationService
        .generate(
            user_id=USER_ID,
            memories=memories,
        )
    )

    return {
        "case_id": case["id"],
        "expected": case["expected"],
        "predicted": (
            "ACCEPT"
            if generated["success"]
            else "REJECT"
        ),
        "reason": generated["reason"],
    }


def run_ablation():

    configurations = {
        "eligibility_only": evaluate_eligibility_only,
        "without_validation": evaluate_without_validation,
        "complete_pipeline": evaluate_case,
    }

    report = {}

    for name, evaluator in configurations.items():

        results = [
            evaluator(case)
            for case in DATASET
        ]

        report[name] = {
            "metrics": (
                calculate_classification_metrics(
                    results
                )
            ),
            "incorrect_predictions": [
                {
                    "case_id": row["case_id"],
                    "expected": row["expected"],
                    "predicted": row["predicted"],
                    "reason": row["reason"],
                }
                for row in results
                if row["expected"] != row["predicted"]
            ],
        }

    return report


# =============================================
# 2. REPEATED LATENCY BENCHMARK
# =============================================

def benchmark_latency():

    rng = random.Random(RANDOM_SEED)

    cases = list(DATASET)

    print("\nWarming up pipeline...")

    for _ in range(WARMUP_ITERATIONS):

        for case in cases:

            evaluate_case(case)

    all_times = []

    accepted_times = []

    rejected_times = []

    eligibility_times = []

    generation_times = []

    validation_times = []

    group_times = defaultdict(list)

    iteration_times = []

    reference_predictions = {
        case["id"]: evaluate_case(case)["predicted"]
        for case in DATASET
    }

    print("\nStarting measured iterations...")

    for iteration in range(BENCHMARK_ITERATIONS):

        rng.shuffle(cases)

        iteration_start = time.perf_counter()

        for case in cases:

            result = evaluate_case(case)

            # Ensure predictions remain stable.
            assert (
                result["predicted"]
                == reference_predictions[case["id"]]
            )

            elapsed = result["total_ms"]

            all_times.append(elapsed)

            eligibility_times.append(
                result["eligibility_ms"]
            )

            if result["rejection_stage"] != "ELIGIBILITY":

                generation_times.append(
                    result["generation_ms"]
                )

            if result["rejection_stage"] not in {
                "ELIGIBILITY",
                "GENERATION",
            }:

                validation_times.append(
                    result["validation_ms"]
                )

            if result["predicted"] == "ACCEPT":

                accepted_times.append(elapsed)

                group_times[
                    result["source_count"]
                ].append(elapsed)

            else:

                rejected_times.append(elapsed)

        iteration_times.append(
            (time.perf_counter() - iteration_start)
            * 1000
        )

        if (iteration + 1) % 20 == 0:

            print(
                f"Completed {iteration + 1}/"
                f"{BENCHMARK_ITERATIONS} iterations"
            )

    assert len(all_times) == (
        len(DATASET) * BENCHMARK_ITERATIONS
    )

    return {
        "unit": "milliseconds",
        "warmup_iterations": WARMUP_ITERATIONS,
        "measured_iterations": BENCHMARK_ITERATIONS,
        "total_measured_cases": len(all_times),
        "all_cases": summarize(all_times),
        "accepted_cases": summarize(accepted_times),
        "rejected_cases": summarize(rejected_times),
        "eligibility_stage": summarize(eligibility_times),
        "generation_stage": summarize(generation_times),
        "validation_stage": summarize(validation_times),
        "full_dataset_iteration": summarize(iteration_times),
        "accepted_group_size_latency": {
            str(size): summarize(values)
            for size, values in sorted(
                group_times.items()
            )
        },
    }


# =============================================
# 3. COMPRESSION BY GROUP SIZE
# =============================================

def benchmark_compression():

    groups = defaultdict(list)

    for case in DATASET:

        result = evaluate_case(case)

        if result["predicted"] == "ACCEPT":

            groups[result["source_count"]].append(
                result
            )

    report = {}

    for size, results in sorted(groups.items()):

        original_words = sum(
            row["original_word_count"]
            for row in results
        )

        optimized_words = sum(
            row["optimized_word_count"]
            for row in results
        )

        original_records = sum(
            row["source_count"]
            for row in results
        )

        optimized_records = len(results)

        report[str(size)] = {
            "accepted_groups": len(results),

            "original_words": original_words,

            "optimized_words": optimized_words,

            "words_saved": (
                original_words - optimized_words
            ),

            "average_word_reduction": round(
                mean([
                    row["word_reduction_percentage"]
                    for row in results
                ]),
                4,
            ),

            "aggregate_word_reduction": round(
                (
                    original_words - optimized_words
                ) / original_words * 100,
                4,
            ),

            "original_context_records":
                original_records,

            "optimized_context_records":
                optimized_records,

            "context_record_reduction": round(
                (
                    original_records
                    - optimized_records
                ) / original_records * 100,
                4,
            ),
        }

    return report


# =============================================
# MAIN BENCHMARK
# =============================================

def run():

    validate_dataset()

    print("\n=== ABLATION STUDY ===\n")

    ablation = run_ablation()

    print(json.dumps(
        ablation,
        indent=2,
    ))

    print("\n=== REPEATED LATENCY BENCHMARK ===\n")

    latency = benchmark_latency()

    print(json.dumps(
        latency,
        indent=2,
    ))

    print("\n=== COMPRESSION BY GROUP SIZE ===\n")

    compression = benchmark_compression()

    print(json.dumps(
        compression,
        indent=2,
    ))

    report = {
        "dataset_version": "consolidation_v1",
        "dataset_size": len(DATASET),
        "random_seed": RANDOM_SEED,
        "environment": {
            "python_version": platform.python_version(),
            "operating_system": platform.platform(),
            "processor": platform.processor(),
            "machine": platform.machine(),
        },
        "ablation_study": ablation,
        "latency_benchmark": latency,
        "compression_benchmark": compression,
    }

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = (
        RESULTS_DIR
        / "consolidation_benchmark.json"
    )

    output_file.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    print(f"\nResults saved to: {output_file}")

    print("\nBENCHMARK COMPLETED")


if __name__ == "__main__":

    run()

import json
import time

from collections import defaultdict
from pathlib import Path
from statistics import mean

from evaluation.consolidation_dataset import (
    DATASET,
    build_memories,
    validate_dataset,
)

from app.services.memory_consolidation_eligibility_service import (
    MemoryConsolidationEligibilityService,
)

from app.services.memory_consolidation_generation_service import (
    MemoryConsolidationGenerationService,
)

from app.services.memory_consolidation_validation_service import (
    MemoryConsolidationValidationService,
)


USER_ID = 1

RESULTS_DIR = Path(__file__).resolve().parent / "results"


# =============================================
# METRIC UTILITIES
# =============================================

def percentage(numerator, denominator):

    if denominator == 0:
        return None

    return round(
        numerator / denominator * 100,
        4,
    )


def average(values):

    return round(mean(values), 4) if values else None


# =============================================
# EVALUATE INDIVIDUAL MEMORY GROUP
# =============================================

def evaluate_case(case):

    memories = build_memories(case)

    original_words = sum(
        len(memory.content.split())
        for memory in memories
    )

    result = {
        "case_id": case["id"],
        "category": case["category"],
        "description": case["description"],
        "expected": case["expected"],
        "predicted": "REJECT",
        "source_count": len(memories),
        "original_memories": case["memories"],
        "rejection_stage": None,
        "reason": None,
        "consolidated_content": None,
        "original_word_count": original_words,
        "optimized_word_count": original_words,
        "word_reduction_percentage": 0.0,
        "preservation_rate": None,
        "unsupported_information_rate": None,
        "eligibility_ms": 0.0,
        "generation_ms": 0.0,
        "validation_ms": 0.0,
        "total_ms": 0.0,
    }

    pipeline_start = time.perf_counter()

    try:

        # =====================================
        # 1. ELIGIBILITY
        # =====================================

        start = time.perf_counter()

        eligibility = (
            MemoryConsolidationEligibilityService
            .evaluate(
                user_id=USER_ID,
                memories=memories,
            )
        )

        result["eligibility_ms"] = (
            time.perf_counter() - start
        ) * 1000

        if not eligibility["eligible"]:

            result["rejection_stage"] = "ELIGIBILITY"

            result["reason"] = eligibility["reason"]

            return result

        # =====================================
        # 2. GENERATION
        # =====================================

        start = time.perf_counter()

        generated = (
            MemoryConsolidationGenerationService
            .generate(
                user_id=USER_ID,
                memories=memories,
            )
        )

        result["generation_ms"] = (
            time.perf_counter() - start
        ) * 1000

        if not generated["success"]:

            result["rejection_stage"] = "GENERATION"

            result["reason"] = generated["reason"]

            return result

        result["consolidated_content"] = (
            generated["content"]
        )

        # =====================================
        # 3. INFORMATION VALIDATION
        # =====================================

        start = time.perf_counter()

        validation = (
            MemoryConsolidationValidationService
            .validate(
                user_id=USER_ID,
                memories=memories,
                generated=generated,
            )
        )

        result["validation_ms"] = (
            time.perf_counter() - start
        ) * 1000

        result["preservation_rate"] = validation.get(
            "preservation_rate"
        )

        result["unsupported_information_rate"] = (
            validation.get(
                "unsupported_information_rate"
            )
        )

        if not validation["valid"]:

            result["rejection_stage"] = "VALIDATION"

            result["reason"] = validation["reason"]

            return result

        # =====================================
        # 4. ACCEPT CONSOLIDATION
        # =====================================

        optimized_words = len(
            generated["content"].split()
        )

        result["predicted"] = "ACCEPT"

        result["reason"] = "VALIDATION_PASSED"

        result["optimized_word_count"] = (
            optimized_words
        )

        result["word_reduction_percentage"] = (
            percentage(
                original_words - optimized_words,
                original_words,
            )
        )

        return result

    finally:

        result["total_ms"] = (
            time.perf_counter() - pipeline_start
        ) * 1000


# =============================================
# CLASSIFICATION METRICS
# =============================================

def calculate_classification_metrics(results):

    tp = sum(
        row["expected"] == "ACCEPT"
        and row["predicted"] == "ACCEPT"
        for row in results
    )

    tn = sum(
        row["expected"] == "REJECT"
        and row["predicted"] == "REJECT"
        for row in results
    )

    fp = sum(
        row["expected"] == "REJECT"
        and row["predicted"] == "ACCEPT"
        for row in results
    )

    fn = sum(
        row["expected"] == "ACCEPT"
        and row["predicted"] == "REJECT"
        for row in results
    )

    return {
        "total_cases": len(results),
        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,
        "accuracy": percentage(
            tp + tn,
            len(results),
        ),
        "precision": percentage(tp, tp + fp),
        "recall": percentage(tp, tp + fn),
        "f1_score": percentage(
            2 * tp,
            2 * tp + fp + fn,
        ),
        "false_positive_rate": percentage(
            fp,
            fp + tn,
        ),
        "false_negative_rate": percentage(
            fn,
            fn + tp,
        ),
        "acceptance_rate": percentage(
            tp + fp,
            len(results),
        ),
    }


# =============================================
# INFORMATION AND COMPRESSION METRICS
# =============================================

def calculate_information_metrics(results):

    accepted = [
        row
        for row in results
        if row["predicted"] == "ACCEPT"
    ]

    validated = [
        row
        for row in results
        if row["preservation_rate"] is not None
        and row["unsupported_information_rate"] is not None
    ]

    original_words = sum(
        row["original_word_count"]
        for row in accepted
    )

    optimized_words = sum(
        row["optimized_word_count"]
        for row in accepted
    )

    original_records = sum(
        row["source_count"]
        for row in accepted
    )

    return {
        "accepted_groups": len(accepted),

        "validated_groups": len(validated),

        "average_accepted_preservation_rate": average([
            row["preservation_rate"]
            for row in accepted
            if row["preservation_rate"] is not None
        ]),

        "average_accepted_unsupported_information_rate": average([
            row["unsupported_information_rate"]
            for row in accepted
            if row["unsupported_information_rate"] is not None
        ]),

        "average_validated_preservation_rate": average([
            row["preservation_rate"]
            for row in validated
        ]),

        "average_validated_unsupported_information_rate": average([
            row["unsupported_information_rate"]
            for row in validated
        ]),

        "original_word_count": original_words,

        "optimized_word_count": optimized_words,

        "average_word_reduction": average([
            row["word_reduction_percentage"]
            for row in accepted
        ]),

        "aggregate_word_reduction": percentage(
            original_words - optimized_words,
            original_words,
        ),

        "original_memory_records": original_records,

        "optimized_context_records": len(accepted),

        "context_record_reduction": percentage(
            original_records - len(accepted),
            original_records,
        ),
    }


# =============================================
# PRELIMINARY LATENCY METRICS
# =============================================

def calculate_latency_metrics(results):

    accepted = [
        row
        for row in results
        if row["predicted"] == "ACCEPT"
    ]

    rejected = [
        row
        for row in results
        if row["predicted"] == "REJECT"
    ]

    return {
        "average_pipeline_ms": average([
            row["total_ms"]
            for row in results
        ]),

        "average_accepted_pipeline_ms": average([
            row["total_ms"]
            for row in accepted
        ]),

        "average_rejected_pipeline_ms": average([
            row["total_ms"]
            for row in rejected
        ]),

        "total_pipeline_ms": round(
            sum(
                row["total_ms"]
                for row in results
            ),
            4,
        ),

        "minimum_pipeline_ms": round(
            min(row["total_ms"] for row in results),
            4,
        ),

        "maximum_pipeline_ms": round(
            max(row["total_ms"] for row in results),
            4,
        ),
    }


# =============================================
# CATEGORY-WISE EVALUATION
# =============================================

def calculate_category_metrics(results):

    categories = defaultdict(list)

    for row in results:

        categories[row["category"]].append(row)

    return {
        category: calculate_classification_metrics(rows)
        for category, rows in categories.items()
    }


# =============================================
# MAIN EVALUATION
# =============================================

def run():

    validate_dataset()

    results = []

    print("\n=== CONSOLIDATION EVALUATION ===\n")

    for case in DATASET:

        result = evaluate_case(case)

        results.append(result)

        correct = (
            result["expected"] == result["predicted"]
        )

        status = "PASS" if correct else "FAIL"

        print(
            f"Case {result['case_id']:02d} | "
            f"{result['category']} | "
            f"Expected={result['expected']} | "
            f"Predicted={result['predicted']} | "
            f"{status} | "
            f"{result['reason']} | "
            f"{result['total_ms']:.4f} ms"
        )

    classification = (
        calculate_classification_metrics(results)
    )

    information = (
        calculate_information_metrics(results)
    )

    latency = calculate_latency_metrics(results)

    categories = calculate_category_metrics(results)

    incorrect = [
        row
        for row in results
        if row["expected"] != row["predicted"]
    ]

    report = {
        "dataset_version": "consolidation_v1",
        "classification_metrics": classification,
        "information_metrics": information,
        "latency_metrics": latency,
        "category_metrics": categories,
        "incorrect_predictions": incorrect,
        "case_results": results,
    }

    # =====================================
    # SAVE RESULTS
    # =====================================

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = (
        RESULTS_DIR
        / "consolidation_evaluation.json"
    )

    output_file.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # =====================================
    # PRINT SUMMARY
    # =====================================

    print("\n=== CLASSIFICATION METRICS ===\n")

    print(json.dumps(
        classification,
        indent=2,
    ))

    print("\n=== INFORMATION METRICS ===\n")

    print(json.dumps(
        information,
        indent=2,
    ))

    print("\n=== LATENCY METRICS ===\n")

    print(json.dumps(
        latency,
        indent=2,
    ))

    print("\n=== CATEGORY-WISE ACCURACY ===\n")

    for category, metrics in categories.items():

        print(
            f"{category}: "
            f"{metrics['accuracy']}%"
        )

    print("\n=== INCORRECT PREDICTIONS ===\n")

    if not incorrect:

        print("No incorrect predictions.")

    else:

        for row in incorrect:

            print(
                f"Case {row['case_id']} | "
                f"Expected={row['expected']} | "
                f"Predicted={row['predicted']} | "
                f"Stage={row['rejection_stage']} | "
                f"Reason={row['reason']}"
            )

    print(f"\nResults saved to: {output_file}")

    print("\nEVALUATION COMPLETED")


if __name__ == "__main__":

    run()

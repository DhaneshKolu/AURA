
import time

from app.services.memory_conflict_resolution import (
    MemoryConflictResolutionService,
)


# Format:
# (
#     description,
#     existing_content,
#     incoming_content,
#     existing_type,
#     incoming_type,
#     genuine_supersession
# )

CASES = [

    # =============================================
    # SUPPORTED TRUE SUPERSESSIONS
    # =============================================

    (
        "Explicit preference reversal",
        "I prefer Java for backend development.",
        "I no longer prefer Java for backend development.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Preference restoration",
        "I no longer prefer Java for backend development.",
        "I prefer Java for backend development.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Explicit restoration with now",
        "I no longer prefer Python for machine learning.",
        "I now prefer Python for machine learning.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Preference without context",
        "I prefer tea.",
        "I no longer prefer tea.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Database preference reversal",
        "I prefer PostgreSQL for relational databases.",
        "I no longer prefer PostgreSQL for relational databases.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Project completion",
        "I am building a project called Atlas.",
        "I have completed a project called Atlas.",
        "PROJECT", "PROJECT", True,
    ),
    (
        "Alternative project wording",
        "I am developing a project called Orion.",
        "I have finished a project called Orion.",
        "PROJECT", "PROJECT", True,
    ),
    (
        "Multiword project name",
        "I am working on a project called Smart Travel Guide.",
        "I have completed a project called Smart Travel Guide.",
        "PROJECT", "PROJECT", True,
    ),

    # =============================================
    # GENUINE BUT CURRENTLY UNSUPPORTED CHANGES
    # =============================================

    (
        "Explicit technology replacement",
        "I prefer Java for backend development.",
        "I prefer Go instead of Java for backend development.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Explicit career goal replacement",
        "My career goal is to become a software engineer.",
        "My career goal is now cloud architect instead of software engineer.",
        "GOAL", "GOAL", True,
    ),
    (
        "Learning activity stopped",
        "I am currently learning Redis.",
        "I have stopped learning Redis.",
        "SKILL", "SKILL", True,
    ),
    (
        "Explicit interest reversal",
        "I am interested in competitive programming.",
        "I am no longer interested in competitive programming.",
        "INTEREST", "INTEREST", True,
    ),
    (
        "Project restart",
        "I have completed a project called Atlas.",
        "I am working on a project called Atlas again.",
        "PROJECT", "PROJECT", True,
    ),
    (
        "Residence change",
        "I currently live in Hyderabad.",
        "I have moved from Hyderabad to Bengaluru.",
        "FACT", "FACT", True,
    ),
    (
        "Preference reversal using dislike",
        "I prefer tea.",
        "I now dislike tea.",
        "PREFERENCE", "PREFERENCE", True,
    ),
    (
        "Equivalent preference context",
        "I prefer Java for backend development.",
        "I no longer prefer Java for backend programming.",
        "PREFERENCE", "PREFERENCE", True,
    ),

    # =============================================
    # NON-CONFLICTING INFORMATION
    # =============================================

    (
        "Exact duplicate",
        "I prefer Java for backend development.",
        "I prefer Java for backend development.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Additional preference",
        "I prefer Java for backend development.",
        "I also prefer Python for backend development.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Different preference context",
        "I prefer Java for backend development.",
        "I prefer Python for machine learning.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Negative preference in different context",
        "I prefer Java for backend development.",
        "I no longer prefer Java for Android development.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Different negative preference",
        "I prefer Java for backend development.",
        "I no longer prefer Python for backend development.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Unspecified context",
        "I prefer Java for backend development.",
        "I no longer prefer Java.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Ambiguous alternative preference",
        "I prefer Java for backend development.",
        "I now prefer Go for backend development.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Additional learning activity",
        "I am currently learning Redis.",
        "I am currently learning PostgreSQL.",
        "SKILL", "SKILL", False,
    ),
    (
        "Additional career goal",
        "My career goal is to become a software engineer.",
        "I also want to become a cloud architect.",
        "GOAL", "GOAL", False,
    ),
    (
        "Different project completion",
        "I am building a project called Atlas.",
        "I have completed a project called Orion.",
        "PROJECT", "PROJECT", False,
    ),
    (
        "Repeated project completion",
        "I have completed a project called Atlas.",
        "I have finished a project called Atlas.",
        "PROJECT", "PROJECT", False,
    ),
    (
        "Different project with similar name",
        "I am building a project called Atlas.",
        "I have completed a project called Atlas Pro.",
        "PROJECT", "PROJECT", False,
    ),

    # =============================================
    # AMBIGUOUS AND UNSAFE STATEMENTS
    # =============================================

    (
        "Hypothetical preference",
        "I prefer Java.",
        "Suppose I no longer prefer Java.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Conditional preference",
        "I prefer Java.",
        "If I no longer prefer Java.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Uncertain preference",
        "I prefer Java.",
        "Maybe I no longer prefer Java.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Quoted preference",
        "I prefer Java.",
        '"I no longer prefer Java."',
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Question rather than assertion",
        "I prefer Java.",
        "I no longer prefer Java?",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Compound preference",
        "I prefer Java.",
        "I no longer prefer Java but I still use it.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Multiple statements",
        "I prefer Java.",
        "I no longer prefer Java. I am unsure.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Different speaker",
        "I prefer Java.",
        "My friend no longer prefers Java.",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Memory type mismatch",
        "I prefer Java.",
        "I no longer prefer Java.",
        "PREFERENCE", "FACT", False,
    ),
    (
        "Case-sensitive project identity",
        "I am building a project called Atlas.",
        "I have completed a project called ATLAS.",
        "PROJECT", "PROJECT", False,
    ),
    (
        "Empty incoming statement",
        "I prefer Java.",
        "",
        "PREFERENCE", "PREFERENCE", False,
    ),
    (
        "Uncertain project completion",
        "I am building a project called Atlas.",
        "I might have completed a project called Atlas.",
        "PROJECT", "PROJECT", False,
    ),
]


def divide(a, b):

    return a / b if b else 0.0


def run():

    tp = fp = tn = fn = 0

    timings = []

    false_positives = []
    false_negatives = []

    print("\n=== CONFLICT RESOLUTION EVALUATION ===\n")

    for index, case in enumerate(CASES, start=1):

        (
            description,
            existing,
            incoming,
            existing_type,
            incoming_type,
            expected,
        ) = case

        start = time.perf_counter()

        predicted = MemoryConflictResolutionService.verify(
            existing_content=existing,
            incoming_content=incoming,
            existing_type=existing_type,
            incoming_type=incoming_type,
        )

        elapsed = (
            time.perf_counter() - start
        ) * 1000

        timings.append(elapsed)

        if expected and predicted:

            tp += 1
            outcome = "TP"

        elif not expected and predicted:

            fp += 1
            outcome = "FP"
            false_positives.append(index)

        elif not expected and not predicted:

            tn += 1
            outcome = "TN"

        else:

            fn += 1
            outcome = "FN"
            false_negatives.append(index)

        print(
            f"{index:02d}. {description}\n"
            f"    Expected={expected} | "
            f"Predicted={predicted} | "
            f"Result={outcome} | "
            f"Latency={elapsed:.4f} ms"
        )

    precision = divide(tp, tp + fp)
    recall = divide(tp, tp + fn)
    accuracy = divide(tp + tn, len(CASES))

    f1 = divide(
        2 * precision * recall,
        precision + recall,
    )

    false_positive_rate = divide(fp, fp + tn)

    print("\n=== CONFUSION MATRIX ===\n")

    print(f"True positives:  {tp}")
    print(f"False positives: {fp}")
    print(f"True negatives:  {tn}")
    print(f"False negatives: {fn}")

    print("\n=== EVALUATION METRICS ===\n")

    print(f"Total cases: {len(CASES)}")
    print(f"Accuracy: {accuracy * 100:.2f}%")
    print(f"Precision: {precision * 100:.2f}%")
    print(f"Recall: {recall * 100:.2f}%")
    print(f"F1-score: {f1 * 100:.2f}%")

    print(
        f"False positive rate: "
        f"{false_positive_rate * 100:.2f}%"
    )

    print(
        f"Average verification latency: "
        f"{sum(timings) / len(timings):.4f} ms"
    )

    print(
        f"Total verification latency: "
        f"{sum(timings):.4f} ms"
    )

    print(f"\nFalse positive cases: {false_positives}")
    print(f"False negative cases: {false_negatives}")

    print("\n=== SAFETY EVALUATION ===\n")

    if fp == 0:

        print(
            "PASS: No incorrect supersession "
            "approvals in this dataset."
        )

    else:

        print(
            "FAIL: Incorrect supersession "
            "approvals detected."
        )


if __name__ == "__main__":

    run()

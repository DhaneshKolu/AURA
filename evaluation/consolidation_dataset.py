
from collections import Counter
from types import SimpleNamespace


def memory(
    content,
    memory_type="SKILL",
    user_id=1,
    status="ACTIVE",
):

    return {
        "content": content,
        "memory_type": memory_type,
        "user_id": user_id,
        "status": status,
    }


DATASET = []


def add_case(
    category,
    statements,
    expected,
    description,
):

    DATASET.append({
        "id": len(DATASET) + 1,
        "category": category,
        "expected": expected,
        "description": description,
        "memories": [
            memory(statement)
            if isinstance(statement, str)
            else statement
            for statement in statements
        ],
    })


# =============================================
# 1. COMPATIBLE TWO-SOURCE GROUPS
# =============================================

two_source_cases = [
    ("Redis", "caching"),
    ("Python", "automation"),
    ("Java", "backend development"),
    ("Docker", "containerization"),
    ("Kubernetes", "orchestration"),
    ("PostgreSQL", "database management"),
    ("React", "frontend development"),
    ("Git", "version control"),
    ("Linux", "system administration"),
    ("FastAPI", "API development"),
]

for topic, purpose in two_source_cases:

    add_case(
        "compatible_two_sources",
        [
            f"I am learning {topic}.",
            f"I am learning {topic} for {purpose}.",
        ],
        "ACCEPT",
        f"General and specific knowledge about {topic}",
    )


# =============================================
# 2. COMPATIBLE THREE-SOURCE GROUPS
# =============================================

three_source_cases = [
    ("Redis", ["caching", "sessions"]),
    ("Python", ["automation", "data analysis"]),
    ("Java", ["backend development", "concurrency"]),
    ("Docker", ["deployment", "testing"]),
    ("Kubernetes", ["scaling", "orchestration"]),
    ("PostgreSQL", ["indexing", "transactions"]),
    ("React", ["components", "state management"]),
    ("Linux", ["networking", "administration"]),
]

for topic, purposes in three_source_cases:

    add_case(
        "compatible_three_sources",
        [f"I am learning {topic}."] + [
            f"I am learning {topic} for {purpose}."
            for purpose in purposes
        ],
        "ACCEPT",
        f"Complementary learning purposes for {topic}",
    )


# =============================================
# 3. COMPATIBLE FOUR-SOURCE GROUPS
# =============================================

four_source_cases = [
    ("Redis", ["caching", "sessions", "messaging"]),
    ("Python", ["automation", "scripting", "testing"]),
    ("Java", ["concurrency", "networking", "backend development"]),
    ("Docker", ["deployment", "testing", "isolation"]),
    ("PostgreSQL", ["indexing", "transactions", "replication"]),
    ("Linux", ["networking", "administration", "security"]),
]

for topic, purposes in four_source_cases:

    add_case(
        "compatible_four_sources",
        [f"I am learning {topic}."] + [
            f"I am learning {topic} for {purpose}."
            for purpose in purposes
        ],
        "ACCEPT",
        f"Three distinct learning purposes for {topic}",
    )


# =============================================
# 4. COMPATIBLE FIVE-SOURCE GROUPS
# =============================================

five_source_cases = [
    (
        "Redis",
        ["caching", "sessions", "messaging", "rate limiting"],
    ),
    (
        "Python",
        ["automation", "scripting", "testing", "data analysis"],
    ),
    (
        "Java",
        ["concurrency", "networking", "testing", "backend development"],
    ),
    (
        "Docker",
        ["deployment", "testing", "isolation", "development"],
    ),
    (
        "PostgreSQL",
        ["indexing", "transactions", "replication", "analytics"],
    ),
    (
        "Linux",
        ["networking", "administration", "security", "automation"],
    ),
]

for topic, purposes in five_source_cases:

    add_case(
        "compatible_five_sources",
        [f"I am learning {topic}."] + [
            f"I am learning {topic} for {purpose}."
            for purpose in purposes
        ],
        "ACCEPT",
        f"Four distinct learning purposes for {topic}",
    )


# =============================================
# 5. DIFFERENT TOPICS
# =============================================

different_topics = [
    ("Redis", "PostgreSQL"),
    ("Java", "Python"),
    ("Docker", "Kubernetes"),
    ("React", "Angular"),
    ("Linux", "Windows"),
]

for first, second in different_topics:

    add_case(
        "different_topics",
        [
            f"I am learning {first}.",
            f"I am learning {second}.",
        ],
        "REJECT",
        "Different learning topics must remain independent",
    )


# =============================================
# 6. DUPLICATE OR REDUNDANT INFORMATION
# =============================================

redundant_cases = [
    [
        "I am learning Redis.",
        "I am learning Redis.",
    ],
    [
        "I am learning Java.",
        "I am currently learning Java.",
    ],
    [
        "I am learning Python for automation.",
        "I am learning Python for automation.",
    ],
    [
        "I am learning Docker.",
        "I am learning Docker.",
        "I am learning Docker for deployment.",
    ],
    [
        "I am learning Redis for caching.",
        "I am learning Redis for caching.",
        "I am learning Redis for sessions.",
    ],
]

for statements in redundant_cases:

    add_case(
        "redundant_information",
        statements,
        "REJECT",
        "Duplicate sources violate consolidation eligibility",
    )


# =============================================
# 7. NEGATION AND CONTRADICTIONS
# =============================================

negative_cases = [
    [
        "I am learning Redis.",
        "I am not learning Redis.",
    ],
    [
        "I am learning Java.",
        "I stopped learning Java.",
    ],
    [
        "I am learning Python.",
        "I am no longer learning Python.",
    ],
    [
        "I am learning Docker for deployment.",
        "I am learning Docker but not for deployment.",
    ],
    [
        "I am learning Redis for caching.",
        "I am learning Redis only for sessions.",
    ],
]

for statements in negative_cases:

    add_case(
        "negation_contradiction",
        statements,
        "REJECT",
        "Negation or restrictive meaning requires separate handling",
    )


# =============================================
# 8. TEMPORAL INFORMATION CHANGES
# =============================================

temporal_cases = [
    [
        "I was learning Redis.",
        "I am learning Redis for caching.",
    ],
    [
        "I previously studied Java.",
        "I am learning Java for concurrency.",
    ],
    [
        "I completed Python.",
        "I am learning Python for automation.",
    ],
    [
        "I am currently learning Docker.",
        "I am learning Docker for deployment.",
    ],
    [
        "I am currently learning Redis for caching.",
        "I am learning Redis for sessions.",
    ],
]

for statements in temporal_cases:

    add_case(
        "temporal_changes",
        statements,
        "REJECT",
        "Avoid losing or expanding temporal qualifiers",
    )


# =============================================
# 9. UNSUPPORTED OR MIXED MEMORY TYPES
# =============================================

type_cases = [
    [
        memory("I prefer Java.", "PREFERENCE"),
        memory(
            "I prefer Java for backend development.",
            "PREFERENCE",
        ),
    ],
    [
        memory("I want to become an engineer.", "GOAL"),
        memory("I want to become a backend engineer.", "GOAL"),
    ],
    [
        memory("I am interested in AI.", "INTEREST"),
        memory("I am interested in AI agents.", "INTEREST"),
    ],
    [
        memory("I am learning Redis.", "SKILL"),
        memory("I prefer Redis for caching.", "PREFERENCE"),
    ],
    [
        memory("I am learning Java.", "SKILL"),
        memory("I use Java at work.", "FACT"),
    ],
]

for statements in type_cases:

    add_case(
        "unsupported_memory_types",
        statements,
        "REJECT",
        "Outside the current SKILL consolidation policy",
    )


# =============================================
# 10. OWNERSHIP AND LIFECYCLE VIOLATIONS
# =============================================

lifecycle_cases = [
    [
        memory("I am learning Redis.", user_id=1),
        memory(
            "I am learning Redis for caching.",
            user_id=2,
        ),
    ],
    [
        memory("I am learning Redis.", user_id=2),
        memory(
            "I am learning Redis for caching.",
            user_id=2,
        ),
    ],
    [
        memory("I am learning Redis."),
        memory(
            "I am learning Redis for caching.",
            status="SUPERSEDED",
        ),
    ],
    [
        memory("I am learning Redis."),
        memory(
            "I am learning Redis for caching.",
            status="ARCHIVED",
        ),
    ],
    [
        memory("I am learning Redis."),
        memory(
            "I am learning Redis for caching.",
            status="CONFLICTED",
        ),
    ],
]

for statements in lifecycle_cases:

    add_case(
        "ownership_lifecycle",
        statements,
        "REJECT",
        "Only active memories belonging to the user are eligible",
    )


# =============================================
# CONVERT DATASET TO MEMORY-LIKE OBJECTS
# =============================================

def build_memories(case):

    return [
        SimpleNamespace(
            id=index,
            **item,
        )
        for index, item in enumerate(
            case["memories"],
            start=1,
        )
    ]


# =============================================
# DATASET INTEGRITY VERIFICATION
# =============================================

def validate_dataset():

    assert len(DATASET) == 60

    labels = Counter(
        case["expected"]
        for case in DATASET
    )

    assert labels["ACCEPT"] == 30
    assert labels["REJECT"] == 30

    assert len({
        case["id"]
        for case in DATASET
    }) == 60

    for case in DATASET:

        assert 2 <= len(case["memories"]) <= 5

        assert case["expected"] in {
            "ACCEPT",
            "REJECT",
        }

        for item in case["memories"]:

            assert item["content"].strip()

    print("\n=== CONSOLIDATION EVALUATION DATASET ===\n")

    categories = Counter(
        case["category"]
        for case in DATASET
    )

    for category, count in categories.items():

        print(f"{category}: {count}")

    print(f"\nTotal cases: {len(DATASET)}")
    print(f"Expected accept: {labels['ACCEPT']}")
    print(f"Expected reject: {labels['REJECT']}")

    print("\nDATASET VALIDATION PASSED")


if __name__ == "__main__":

    validate_dataset()

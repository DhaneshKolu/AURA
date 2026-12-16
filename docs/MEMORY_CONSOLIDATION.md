# AURA — Memory Consolidation Framework

## 1. Introduction

Memory consolidation is a component of AURA (Adaptive Unified Reasoning Architecture for Personalized AI Agents) designed to combine compatible persistent memories into compact representations while preserving their original information and provenance.

The objective is to reduce redundant context supplied to AI agents without destructively modifying original user memories or introducing unsupported information.

## 2. Problem Statement

Persistent AI memory systems accumulate information through repeated user interactions. Over time, related memories may increase retrieval redundancy, context length and processing overhead.

Semantic similarity alone cannot guarantee that two memories are compatible. Similar statements may contain contradictions, temporal changes, restrictive qualifiers or different contextual meanings.

Unrestricted LLM-based consolidation may additionally introduce unsupported information or omit important source details.

## 3. Proposed Architecture

AURA implements a conservative, deterministic and provenance-aware memory consolidation framework.

The architecture consists of:

1. Semantic candidate discovery.
2. Consolidation eligibility verification.
3. Deterministic consolidation generation.
4. Structured information validation.
5. Consolidation persistence and provenance tracking.
6. Source-change invalidation and deletion handling.
7. Retrieval-time revalidation and context optimization.

The initial implementation supports structured SKILL memories containing compatible learning statements, with group sizes ranging from two to five source memories.

## 4. Implementation Components

### 4.1 Candidate Discovery

Semantic similarity is used to identify potentially related active memories belonging to the same user and memory category.

The initial candidate similarity threshold is 0.65.

Similarity is treated as a candidate discovery mechanism rather than sufficient evidence for consolidation.

### 4.2 Eligibility Verification

The eligibility service verifies:

- User ownership.
- Active memory lifecycle status.
- Supported memory categories.
- Group size constraints.
- Absence of verified duplicates and conflicts.
- Compatible learning topics.
- Distinct contextual information.
- Supported statement structure.

Ineligible groups are rejected without consolidation.

### 4.3 Deterministic Generation

The generation service combines compatible source statements into a structured representation without invoking an LLM.

Example:

Original memories:

- I am learning Redis.
- I am learning Redis for caching.
- I am learning Redis for sessions.

Consolidated memory:

I am learning Redis for caching and sessions.

### 4.4 Structured Information Validation

Source statements and generated statements are converted into structured assertions.

The validation service compares the source and generated assertion sets to identify missing or unsupported information.

A consolidation is accepted only when all source assertions are preserved and no unsupported assertions are introduced.

### 4.5 Provenance Tracking

Consolidated memories are stored separately from original memories.

Each consolidation maintains:

- Source memory identifiers.
- User ownership.
- Source content and type fingerprints.
- Generation method.
- Validation details.
- Lifecycle status.
- Validation and invalidation timestamps.

SHA-256 fingerprints are generated from source content and memory type.

### 4.6 Lifecycle Management

Consolidations are invalidated when dependent source knowledge is modified or superseded through the supported memory service operations.

Deleting a source memory purges associated consolidation records identified through their provenance relationships.

Original memories are not deleted as part of consolidation.

### 4.7 Retrieval-Time Optimization

Before replacing retrieved memories with a consolidated representation, the retrieval service verifies ownership, lifecycle status, provenance, source fingerprints, information validity and complete source availability.

Retrieved source fingerprints must match the validated source fingerprints.

Replacement is performed only when the consolidated representation reduces context word count.

If verification fails, the original retrieved context is retained.

## 5. Experimental Methodology

### 5.1 Evaluation Dataset

A balanced synthetic dataset containing 60 labelled memory groups was constructed.

| Category | Cases |
|---|---:|
| Compatible two-source groups | 10 |
| Compatible three-source groups | 8 |
| Compatible four-source groups | 6 |
| Compatible five-source groups | 6 |
| Different topics | 5 |
| Duplicate or redundant information | 5 |
| Negation and contradiction | 5 |
| Temporal information changes | 5 |
| Unsupported or mixed memory types | 5 |
| Ownership and lifecycle violations | 5 |
| Total | 60 |

The dataset contains 30 expected acceptance cases and 30 expected rejection cases.

Labels follow the intended conservative consolidation policy.

### 5.2 Evaluation Metrics

The evaluation measures accuracy, precision, recall, F1-score, false positive rate, false negative rate, information preservation, unsupported information, context word reduction, context record reduction and execution latency.

Information preservation and unsupported information are measured using structured assertion comparisons.

### 5.3 Performance Benchmark

The benchmark uses:

- Five warm-up iterations.
- 100 measured iterations.
- 60 cases per iteration.
- 6,000 measured pipeline executions.
- Deterministically shuffled case order using random seed 42.
- High-resolution execution timing using Python perf_counter.

Latency measurements exclude semantic candidate discovery, database operations, network communication and LLM inference.

## 6. Experimental Results

### 6.1 Classification Performance

| Metric | Result |
|---|---:|
| True positives | 30 |
| True negatives | 30 |
| False positives | 0 |
| False negatives | 0 |
| Accuracy | 100% |
| Precision | 100% |
| Recall | 100% |
| F1-score | 100% |
| False positive rate | 0% |
| False negative rate | 0% |

All 60 synthetic evaluation cases matched their expected decisions.

### 6.2 Information Integrity

| Metric | Result |
|---|---:|
| Accepted groups | 30 |
| Groups reaching validation | 32 |
| Average accepted information preservation | 100% |
| Average accepted unsupported information | 0% |
| Average preservation across validated outputs | 100% |
| Average unsupported information across validated outputs | 1.3021% |

Two generated outputs were rejected because they expanded explicit temporal qualifiers beyond the source assertions.

### 6.3 Ablation Study

| Metric | Eligibility only | Without validation | Complete pipeline |
|---|---:|---:|---:|
| Accuracy | 96.6667% | 96.6667% | 100% |
| Precision | 93.75% | 93.75% | 100% |
| Recall | 100% | 100% | 100% |
| F1-score | 96.7742% | 96.7742% | 100% |
| False positive rate | 6.6667% | 6.6667% | 0% |
| False positives | 2 | 2 | 0 |

The structured validation stage eliminated both incorrect acceptances without introducing additional false negatives on the evaluated dataset.

### 6.4 Context Compression

| Metric | Original | Optimized | Reduction |
|---|---:|---:|---:|
| Context words | 541 | 251 | 53.6044% |
| Context records | 98 | 30 | 69.3878% |

The mean per-group word reduction was 50.0133%.

These measurements apply to accepted groups and represent context compression rather than physical database storage reduction.

### 6.5 Compression by Group Size

| Source count | Groups | Original words | Optimized words | Aggregate word reduction | Record reduction |
|---:|---:|---:|---:|---:|---:|
| 2 | 10 | 106 | 66 | 37.7358% | 50% |
| 3 | 8 | 131 | 67 | 48.8550% | 66.6667% |
| 4 | 6 | 133 | 55 | 58.6466% | 75% |
| 5 | 6 | 171 | 63 | 63.1579% | 80% |

Larger compatible groups demonstrated greater context compression within the evaluated dataset.

### 6.6 Repeated Latency Benchmark

All measurements are in milliseconds.

| Metric | All cases | Accepted cases | Rejected cases |
|---|---:|---:|---:|
| Samples | 6000 | 3000 | 3000 |
| Mean | 0.223066 | 0.416810 | 0.029322 |
| Median | 0.121350 | 0.288450 | 0.021600 |
| Standard deviation | 0.312908 | 0.344159 | 0.048085 |
| Minimum | 0.000700 | 0.105200 | 0.000700 |
| Maximum | 4.032100 | 4.032100 | 0.748800 |
| P95 | 0.745875 | 1.040740 | 0.134305 |
| P99 | 1.456340 | 1.667803 | 0.215402 |

### 6.7 Latency by Group Size

| Source count | Samples | Mean latency (ms) | P95 latency (ms) |
|---:|---:|---:|---:|
| 2 | 1000 | 0.163672 | 0.322460 |
| 3 | 800 | 0.315209 | 0.619655 |
| 4 | 600 | 0.545304 | 1.091400 |
| 5 | 600 | 0.845681 | 1.652920 |

The pairwise eligibility checking component performs n(n−1)/2 comparisons in a complete pass, resulting in quadratic growth in the number of pairs.

The current maximum group size of five bounds the number of pairs per pass.

## 7. Software Verification

The implementation was verified through memory regression tests, database integration tests and memory-search agent integration tests.

The project reported:

- 302 memory regression tests passed, based on developer confirmation.
- 16 database integration checks passed.
- 9 agent integration checks passed.
- 60 labelled consolidation evaluation cases matched expected decisions.
- 6,000 repeated benchmark executions completed with stable predictions.

These tests provide evidence for the evaluated implementation paths, but do not establish complete system correctness.

## 8. Research Contributions

The implemented framework demonstrates:

1. Deterministic memory consolidation without LLM generation.
2. Separation of semantic candidate discovery from consolidation eligibility.
3. Structured information preservation and unsupported-information validation.
4. Non-destructive consolidation with source provenance.
5. Lifecycle-aware invalidation of derived memories.
6. Retrieval-time source fingerprint verification.
7. Measurable context compression.
8. Experimental evidence for the contribution of structured validation through an ablation study.

These are contributions of the implemented AURA framework. Claims of novelty relative to existing published research require a separate literature comparison.

## 9. Limitations

The evaluation dataset is synthetic, balanced and informed by the current implementation.

The reported 100% accuracy does not establish equivalent performance on unrestricted natural-language conversations or independently collected user data.

The current consolidation grammar supports a restricted subset of SKILL memories.

The structured validator shares assumptions with the generation and eligibility services and is not an independent semantic ground-truth evaluator.

The benchmark evaluates repeated executions of 60 cases rather than 6,000 independent memory groups.

Word reduction is not equivalent to tokenizer-measured LLM token reduction.

Context record reduction does not imply database storage reduction because original memories and provenance are retained.

The benchmark excludes candidate discovery, database persistence, retrieval-time validation and LLM response generation.

Complete concurrent transaction safety, cross-store consistency, automatic consolidation scheduling and large-scale performance require further investigation.

## 10. Reproducibility

Run the dataset validation:

`python -m evaluation.consolidation_dataset`

Run the classification evaluation:

`python -m evaluation.evaluate_consolidation`

Run the performance benchmark:

`python -m evaluation.benchmark_consolidation`

Run memory regression tests:

`python -m unittest discover -s tests -p "test_memory_*.py"`

Generated reports:

- evaluation/results/consolidation_evaluation.json
- evaluation/results/consolidation_benchmark.json

The benchmark JSON includes the recorded execution environment and experimental configuration.

## 11. Future Work

Future extensions include:

- Adaptive memory importance and prioritization.
- Memory access-frequency and recency modelling.
- Memory decay and retention policies.
- Adaptive context allocation.
- Automatic consolidation scheduling.
- Support for additional memory categories.
- Independently labelled natural-language evaluation.
- Token-level context compression measurements.
- End-to-end agent response quality and latency evaluation.

## 12. Conclusion

The AURA memory consolidation framework demonstrates that conservative deterministic consolidation, structured validation and provenance-aware retrieval can reduce memory context while preserving structured source information within the evaluated scope.

The framework achieved 53.6044% aggregate word reduction and 69.3878% context record reduction across accepted synthetic memory groups.

The ablation study demonstrated the contribution of structured validation by eliminating two incorrect acceptances.

The measured results establish a foundation for subsequent adaptive memory management and end-to-end AI agent evaluation.
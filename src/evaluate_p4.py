
import json
from difflib import SequenceMatcher
from pathlib import Path


# =====================================================
# 1. PATHS
# =====================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

GOLD_PATH = (
    PROJECT_ROOT / "tests" / "gold_triples_reference.jsonl"
)

LLM_PATH = (
    PROJECT_ROOT / "data" / "graph" /
    "triples_llm_antibiotiques_p4.jsonl"
)

OUTPUT_DIR = PROJECT_ROOT / "evaluation_gold_llm"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =====================================================
# 2. CHECK FILES
# =====================================================

if not GOLD_PATH.exists():
    raise FileNotFoundError(
        f"Gold file not found: {GOLD_PATH}"
    )

if not LLM_PATH.exists():
    raise FileNotFoundError(
        f"LLM file not found: {LLM_PATH}"
    )


# =====================================================
# 3. LOAD JSONL FILES
# =====================================================

def load_jsonl(path):
    records = []

    with open(path, "r", encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(
                    f"Invalid JSON in {path}, line "
                    f"{line_number}: {e}"
                )

    return records


gold_rows = load_jsonl(GOLD_PATH)
llm_rows = load_jsonl(LLM_PATH)


# =====================================================
# 4. VALIDATE REQUIRED FIELDS
# =====================================================

REQUIRED_FIELDS = {
    "subject",
    "predicate",
    "object",
    "chunk_id"
}


def validate_records(records, name):
    if not records:
        raise ValueError(f"{name} file is empty.")

    for i, record in enumerate(records, start=1):
        missing = REQUIRED_FIELDS - set(record.keys())

        if missing:
            raise ValueError(
                f"{name}, record {i}: missing fields "
                f"{sorted(missing)}"
            )


validate_records(gold_rows, "Gold")
validate_records(llm_rows, "LLM")


# =====================================================
# 5. NORMALIZE VALUES
# =====================================================

def normalize(value):
    if value is None:
        return ""
    return str(value).strip()


for record in gold_rows + llm_rows:
    for field in REQUIRED_FIELDS:
        record[field] = normalize(record[field])


# =====================================================
# 6. FILTER LLM BY GOLD CHUNKS
# =====================================================

gold_chunks = {
    record["chunk_id"]
    for record in gold_rows
}

llm_filtered = [
    record
    for record in llm_rows
    if record["chunk_id"] in gold_chunks
]


# =====================================================
# 7. BUILD UNIQUE FACT SETS
# =====================================================

def fact_tuple(record):
    return (
        record["subject"],
        record["predicate"],
        record["object"]
    )


gold_set = {
    fact_tuple(record)
    for record in gold_rows
}

llm_set = {
    fact_tuple(record)
    for record in llm_filtered
}


# =====================================================
# 8. RELAXED MATCHING
# =====================================================

def clean_tokens(obj):

    obj = obj.lower().split("_", 1)[-1]

    stop_words = {
        "of", "the", "to", "in", "or", "and",
        "with", "by", "due", "caused", "any",
        "known", "history", "prior", "use",
        "associated", "other", "for", "a", "an"
    }

    return {
        word.rstrip("s")
        for word in obj.split("_")
        if word and word not in stop_words
    }


def relaxed_match(obj1, obj2):

    s1 = obj1.lower().split("_", 1)[-1]
    s2 = obj2.lower().split("_", 1)[-1]

    if (
        s1 == s2
        or s1 in s2
        or s2 in s1
        or SequenceMatcher(None, s1, s2).ratio() >= 0.72
    ):
        return True

    t1 = clean_tokens(obj1)
    t2 = clean_tokens(obj2)

    if not t1 or not t2:
        return False

    intersection = len(t1 & t2)
    union = len(t1 | t2)

    jaccard = intersection / union
    containment = intersection / min(len(t1), len(t2))

    return jaccard >= 0.45 or containment >= 0.75


# =====================================================
# 9. EXACT MATCHING
# =====================================================

exact_matches = gold_set & llm_set

exact_tp = len(exact_matches)
exact_fp = len(llm_set - gold_set)
exact_fn = len(gold_set - llm_set)


# =====================================================
# 10. RELAXED ONE-TO-ONE MATCHING
# =====================================================

def is_relaxed_match(gold_fact, llm_fact):

    gs, gp, go = gold_fact
    ls, lp, lo = llm_fact

    return (
        gs == ls
        and gp == lp
        and relaxed_match(go, lo)
    )


unmatched_llm = set(llm_set)

relaxed_matches = []

for gold_fact in sorted(gold_set):

    candidates = [
        llm_fact
        for llm_fact in unmatched_llm
        if is_relaxed_match(gold_fact, llm_fact)
    ]

    if candidates:

        best = max(
            candidates,
            key=lambda fact: SequenceMatcher(
                None,
                gold_fact[2].lower(),
                fact[2].lower()
            ).ratio()
        )

        relaxed_matches.append(
            (gold_fact, best)
        )

        unmatched_llm.remove(best)


relaxed_tp = len(relaxed_matches)
relaxed_fp = len(llm_set) - relaxed_tp
relaxed_fn = len(gold_set) - relaxed_tp


# =====================================================
# 11. CALCULATE METRICS
# =====================================================

def calculate_metrics(tp, fp, fn):

    precision = (
        tp / (tp + fp)
        if (tp + fp) > 0 else 0
    )

    recall = (
        tp / (tp + fn)
        if (tp + fn) > 0 else 0
    )

    f1 = (
        2 * precision * recall / (precision + recall)
        if (precision + recall) > 0 else 0
    )

    return {
        "TP": tp,
        "FP": fp,
        "FN": fn,
        "Precision": precision,
        "Recall": recall,
        "F1": f1
    }


exact_metrics = calculate_metrics(
    exact_tp,
    exact_fp,
    exact_fn
)

relaxed_metrics = calculate_metrics(
    relaxed_tp,
    relaxed_fp,
    relaxed_fn
)


# =====================================================
# 12. SAVE CSV RESULTS
# =====================================================

def save_csv(filename, rows, fieldnames):

    import csv

    path = OUTPUT_DIR / filename

    with open(
        path,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(rows)


# Exact matches

save_csv(
    "exact_matches.csv",
    [
        {
            "subject": s,
            "predicate": p,
            "object": o
        }
        for s, p, o in sorted(exact_matches)
    ],
    ["subject", "predicate", "object"]
)


# LLM facts not found in Gold

save_csv(
    "exact_llm_not_in_gold.csv",
    [
        {
            "subject": s,
            "predicate": p,
            "object": o
        }
        for s, p, o in sorted(llm_set - gold_set)
    ],
    ["subject", "predicate", "object"]
)


# Gold facts not found by LLM

save_csv(
    "exact_gold_not_found.csv",
    [
        {
            "subject": s,
            "predicate": p,
            "object": o
        }
        for s, p, o in sorted(gold_set - llm_set)
    ],
    ["subject", "predicate", "object"]
)


# Relaxed matches

save_csv(
    "relaxed_matches.csv",
    [
        {
            "gold_subject": g[0],
            "gold_predicate": g[1],
            "gold_object": g[2],
            "llm_subject": l[0],
            "llm_predicate": l[1],
            "llm_object": l[2]
        }
        for g, l in relaxed_matches
    ],
    [
        "gold_subject",
        "gold_predicate",
        "gold_object",
        "llm_subject",
        "llm_predicate",
        "llm_object"
    ]
)


# =====================================================
# 13. SAVE METRICS JSON
# =====================================================

results = {

    "gold_file": GOLD_PATH.name,
    "llm_file": LLM_PATH.name,

    "gold_rows": len(gold_rows),
    "gold_unique_facts": len(gold_set),

    "gold_unique_chunks": len(gold_chunks),

    "llm_total_evidence_rows": len(llm_rows),
    "llm_filtered_evidence_rows": len(llm_filtered),
    "llm_unique_facts_in_gold_chunks": len(llm_set),

    "exact": exact_metrics,
    "relaxed": relaxed_metrics
}


with open(
    OUTPUT_DIR / "metrics.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        results,
        f,
        indent=4,
        ensure_ascii=False
    )


# =====================================================
# 14. DISPLAY RESULTS
# =====================================================

print("\n====================================")
print("       GOLD vs LLM EVALUATION")
print("====================================")

print("\nDATA SUMMARY")

print("Gold records:", len(gold_rows))
print("Gold unique facts:", len(gold_set))
print("Gold unique chunks:", len(gold_chunks))

print("LLM total records:", len(llm_rows))
print("LLM records in Gold chunks:", len(llm_filtered))
print("LLM unique facts:", len(llm_set))


print("\n====================================")
print("           EXACT MATCH")
print("====================================")

for key, value in exact_metrics.items():

    if key in ("Precision", "Recall", "F1"):
        print(f"{key}: {value * 100:.2f}%")
    else:
        print(f"{key}: {value}")


print("\n====================================")
print("          RELAXED MATCH")
print("====================================")

for key, value in relaxed_metrics.items():

    if key in ("Precision", "Recall", "F1"):
        print(f"{key}: {value * 100:.2f}%")
    else:
        print(f"{key}: {value}")


print("\n====================================")
print("OUTPUT FILES")
print("====================================")

print("Results folder:", OUTPUT_DIR)

print("1. exact_matches.csv")
print("2. exact_llm_not_in_gold.csv")
print("3. exact_gold_not_found.csv")
print("4. relaxed_matches.csv")
print("5. metrics.json")

print("\nEvaluation completed successfully.")

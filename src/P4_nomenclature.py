import json
import re
import unicodedata

# 1. Comprehensive active ingredients dictionary (includes existing + missing INNs/DCIs)
ACTIVE_INGREDIENTS_DICT = {
    # Existing core substances (examples from your file - add the rest of your list here)
    "paracetamol": "DRUG_01_paracetamol",
    "acetaminophen": "DRUG_01_paracetamol",
    "tramadol": "DRUG_10_tramadol",
    "amlodipine": "DRUG_27_amlodipine",
    "ramipril": "DRUG_30_ramipril",
    "hydrochlorothiazide": "DRUG_37_hydrochlorothiazide",
    "hctz": "DRUG_37_hydrochlorothiazide",
    "hct": "DRUG_37_hydrochlorothiazide",
    "captopril": "DRUG_38_captopril",
    "ibuprofen": "DRUG_39_ibuprofen",
    "ibuprofene": "DRUG_39_ibuprofen",
    "metronidazole": "DRUG_40_metronidazole",
    "gentamicine": "DRUG_41_gentamicine",
    "gentamicin": "DRUG_41_gentamicine",
    # Newly added active ingredients to fix combination drugs
    "irbesartan": "DRUG_42_irbesartan",
    "candesartan": "DRUG_43_candesartan",
    "telmisartan": "DRUG_44_telmisartan",
    "olmesartan": "DRUG_45_olmesartan",
    "valsartan": "DRUG_46_valsartan",
    "imidapril": "DRUG_47_imidapril",
    "pseudoephedrine": "DRUG_48_pseudoephedrine",
    "dextropropoxyphene": "DRUG_49_dextropropoxyphene",
    "prifinium": "DRUG_50_prifinium",
    "triprolidine": "DRUG_51_triprolidine",
    "chlorpheniramine": "DRUG_52_chlorpheniramine",
}

# 2. Common spelling corrections from the source (MIPH) and normalization
SPELLING_CORRECTIONS = {
    "co avsart": "co avasart",
    "co-avsart": "co-avasart",
    "metronidqzazole": "metronidazole",
    "o,3%": "0.3%",
}

# 3. Explicit pharmaceutical overrides (when the MIPH source itself is misclassified)
BRAND_OVERRIDES = {
    "tanatril": ["DRUG_47_imidapril"],
    "tanatril +": ["DRUG_47_imidapril", "DRUG_37_hydrochlorothiazide"],
    "tanatril plus": ["DRUG_47_imidapril", "DRUG_37_hydrochlorothiazide"],
    "tramceta lp": ["DRUG_10_tramadol", "DRUG_01_paracetamol"],
    "trapal": ["DRUG_10_tramadol", "DRUG_01_paracetamol"],
    "riabal compound": ["DRUG_50_prifinium", "DRUG_01_paracetamol"],
}


def normalize_text(text: str) -> str:
    """Cleans text, removes accents/diacritics, and fixes typos."""
    if not text:
        return ""
    text = text.lower().strip()
    # Strip accents (e.g., é -> e)
    text = "".join(
        c
        for c in unicodedata.normalize("NFD", text)
        if unicodedata.category(c) != "Mn"
    )
    for typo, fix in SPELLING_CORRECTIONS.items():
        text = text.replace(typo, fix)
    return text


def generate_brand_id(brand_name: str) -> str:
    """Generates a unique ID while preserving (+) suffixes to prevent entity collisions."""
    clean_name = normalize_text(brand_name)
    # Replace '+' sign with '_plus_' before stripping special characters
    clean_name = re.sub(r"\s*\+\s*", "_plus_", clean_name)
    # Replace spaces and hyphens with underscores
    clean_name = re.sub(r"[^a-z0-9]+", "_", clean_name)
    clean_name = clean_name.strip("_")
    return f"BRAND_{clean_name}"


def extract_active_ingredients(brand_name: str, dci_text: str):
    """Extracts all active ingredients in a drug (monotherapy or combination)."""
    clean_brand = normalize_text(brand_name)

    # 1. Check if an explicit pharmaceutical override exists for this brand
    for override_key, forced_ingredients in BRAND_OVERRIDES.items():
        if (
            clean_brand == override_key
            or clean_brand.startswith(override_key + " ")
            or clean_brand.startswith(override_key + "/")
        ):
            return forced_ingredients, []

    clean_dci = normalize_text(dci_text)
    # Split the DCI column by standard combination delimiters (+, /, &, et, and)
    segments = re.split(r"\s*(?:\+|/|&|,|\bet\b|\band\b)\s*", clean_dci)

    matched_ingredients = []
    unmapped_ingredients = []

    for segment in segments:
        segment = segment.strip()
        if not segment:
            continue

        found = False
        # Search for a match in the active ingredients dictionary
        for dci_key, dci_id in ACTIVE_INGREDIENTS_DICT.items():
            # Use word boundaries (\b) to avoid false partial matches
            if re.search(rf"\b{re.escape(dci_key)}\b", segment):
                if dci_id not in matched_ingredients:
                    matched_ingredients.append(dci_id)
                found = True
                break

        if not found:
            unmapped_ingredients.append(segment)

    return matched_ingredients, unmapped_ingredients


def process_miph_records(records: list, output_jsonl_path: str, log_path: str):
    """
    Processes MIPH rows, generates a 100% valid JSONL file, and logs missing DCIs.
    records: list of dicts {'brand': ..., 'dci': ..., 'source_id': ...}
    """
    valid_triples = []
    unmapped_log = []

    for row in records:
        raw_brand = row.get("brand", "")
        raw_dci = row.get("dci", "")
        source_id = row.get("source_id", "")

        brand_id = generate_brand_id(raw_brand)
        matched_ingredients, unmapped_ingredients = extract_active_ingredients(
            raw_brand, raw_dci
        )

        # Log any unrecognized substance to avoid silent partial extractions
        if unmapped_ingredients:
            unmapped_log.append({
                "source_id": source_id,
                "brand": raw_brand,
                "raw_dci": raw_dci,
                "unmapped": unmapped_ingredients,
                "partial_matches": matched_ingredients,
            })

        # Create a separate JSON line for each active ingredient in the drug
        for dci_id in matched_ingredients:
            triple = {
                "subject": brand_id,
                "predicate": "has_active_ingredient",
                "object": dci_id,
                "source_id": source_id,
                "source_type": "miph",
                "extractor": "P4_nomenclature_v2",
            }
            valid_triples.append(triple)

    # Safely write the JSONL file (ensures integrity of the final line)
    with open(output_jsonl_path, "w", encoding="utf-8") as f:
        for item in valid_triples:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    # Save the report of missing substances in the dictionary
    if unmapped_log:
        with open(log_path, "w", encoding="utf-8") as log_file:
            json.dump(unmapped_log, log_file, ensure_ascii=False, indent=2)

    print(f"Extraction successful: {len(valid_triples)} valid relations generated.")
    print(f"Records containing DCIs missing from dictionary: {len(unmapped_log)}")


# --- Example execution on the problematic cases identified in your file ---
if __name__ == "__main__":
    sample_records = [
        {"brand": "COAPROVEL", "dci": "IRBESARTAN + HYDROCHLOROTHIAZIDE", "source_id": "miph_retraits_row_01265"},
        {"brand": "TANATRIL", "dci": "IMIDAPRIL", "source_id": "miph_retraits_row_01119"},
        {"brand": "TANATRIL +", "dci": "IMIDAPRIL + HYDROCHLOROTHIAZIDE", "source_id": "miph_retraits_row_01448"},
        {"brand": "TRAMCETA LP", "dci": "TRAMADOL", "source_id": "miph_retraits_row_00371"},
        {"brand": "TRAPAL", "dci": "PARACETAMOL + TRAMADOL", "source_id": "miph_retraits_row_00223"},
        {"brand": "CO AVSART", "dci": "IRBESARTAN + HYDROCHLOROTHIAZIDE", "source_id": "miph_retraits_row_01266"},
    ]

    process_miph_records(
        sample_records, "clean_knowledge_graph.jsonl", "missing_dci_report.json"
    )
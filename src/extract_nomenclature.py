import argparse
import csv
import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

# 1. تصحيح الأخطاء الإملائية الواردة في المدونة الرسمية MIPH
TYPO_FIXES = {
    "ibuprofne": "ibuprofen",
    "ibuprofene": "ibuprofen",
    "amplodipine": "amlodipine",
    "hydrachlorothiazide": "hydrochlorothiazide",
    "metronidqzazole": "metronidazole",
    "physioipharm": "physiopharm",
    "acide_clavulanique": "clavulanic_acid",
    "clavulanate": "clavulanic_acid",
    "trimetoprime": "trimethoprime",
    "co_avsart": "co_avasart",
}

# 2. تصحيح أخطاء التصنيف الصريحة في مصدر MIPH (للمواد الموجودة ضمن الـ 40)
BRAND_OVERRIDES = {
    # TANATRIL هو Imidapril (خارج الـ 40)، لذا يجب منعه من الارتباط خطأً بـ Ramipril
    "BRAND_tanatril": [],
    "BRAND_tanatril_plus": [],
    # TRAMCETA LP و TRAPAL هما مزيج Tramadol + Paracetamol (كلاهما ضمن الـ 40!)
    "BRAND_tramceta_lp": ["DRUG_01_paracetamol", "DRUG_10_tramadol"],
    "BRAND_trapal": ["DRUG_01_paracetamol", "DRUG_10_tramadol"],
    # RIABAL COMPOUND يحتوي على Prifinium (خارج الـ 40) + Paracetamol، فلا يُربط جزئياً
    "BRAND_riabal_compound": [],
}


def slugify(text: str, preserve_plus: bool = False) -> str:
    """Normalize text into an ontology-compliant ASCII snake_case identifier."""
    text = unicodedata.normalize("NFKD", str(text or ""))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.lower().strip()
    if preserve_plus:
        text = re.sub(r"\s*\+\s*", "_plus_", text)
    text = re.sub(r"[^a-z0-9]+", "_", text)
    slug = re.sub(r"_+", "_", text).strip("_")
    for wrong, right in TYPO_FIXES.items():
        slug = slug.replace(wrong, right)
    return slug


def load_canonical_drugs(entities_path: Path) -> dict[str, str]:
    """Load canonical DRUG_01..DRUG_40 IDs and DCI aliases from entities.csv."""
    mapping = {}
    if not entities_path.exists():
        return mapping
    with entities_path.open("r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            eid = (row.get("drug_id") or row.get("entity_id") or "").strip()
            if not eid.startswith("DRUG_"):
                continue
            mapping[eid.lower()] = eid
            short_name = re.sub(r"^DRUG_\d+_", "", eid)
            mapping[slugify(short_name)] = eid
            for col in ("dci_fr", "dci_en"):
                val = row.get(col, "")
                for part in re.split(r"[|,;]", val):
                    s = slugify(part)
                    if s:
                        mapping[s] = eid
    return mapping


def resolve_all_canonical_drug_ids(
    brand_id: str, catalogue_dci: str | None, dci: str, canonical_map: dict[str, str]
) -> list[str]:
    """
    Resolve record to ALL matching canonical DRUG_XX_<name> IDs.
    Strictly rejects partial matches for combination drugs if any ingredient is outside the 40-drug ontology.
    """
    # 0. Check explicit brand overrides first
    if brand_id in BRAND_OVERRIDES:
        return sorted(BRAND_OVERRIDES[brand_id])

    full_dci_slug = slugify(dci)

    # 1. Unified combination rules (within the 40 drugs)
    has_amox = "amoxicilline" in full_dci_slug or "amoxicillin" in full_dci_slug
    has_clav = "clavulan" in full_dci_slug
    if has_amox and has_clav:
        return [
            next(
                (v for v in canonical_map.values() if v.startswith("DRUG_14_")),
                "DRUG_14_amoxicilline_acide_clavulanique",
            )
        ]

    has_para = "paracetamol" in full_dci_slug
    has_cod = "codein" in full_dci_slug
    if has_para and has_cod:
        return [
            next(
                (v for v in canonical_map.values() if v.startswith("DRUG_11_")),
                "DRUG_11_paracetamol_codeine",
            )
        ]

    has_sulfa = "sulfamethoxazole" in full_dci_slug
    has_trim = "trimethoprime" in full_dci_slug or "trimethoprim" in full_dci_slug
    if (has_sulfa and has_trim) or "cotrimoxazole" in full_dci_slug:
        return [
            next(
                (v for v in canonical_map.values() if v.startswith("DRUG_23_")),
                "DRUG_23_cotrimoxazole",
            )
        ]

    # 2. Split DCI by combination separators (+, /, ;) to inspect EVERY active ingredient
    raw_parts = [p.strip() for p in re.split(r"[+/;]", str(dci or "")) if p.strip()]
    if not raw_parts:
        raw_parts = [str(dci or "")]

    sorted_aliases = sorted(canonical_map.keys(), key=len, reverse=True)
    found_ids = set()

    for part in raw_parts:
        s = slugify(part)
        if not s:
            continue

        matched_id = None
        if s in canonical_map:
            matched_id = canonical_map[s]
        else:
            for alias_slug in sorted_aliases:
                if len(alias_slug) >= 5 and re.search(
                    rf"(?:^|_){re.escape(alias_slug)}(?:_|$)", s
                ):
                    matched_id = canonical_map[alias_slug]
                    break
            if not matched_id:
                first_token = s.split("_")[0]
                if first_token in canonical_map:
                    matched_id = canonical_map[first_token]

        # CRITICAL: If ANY ingredient in a combination drug is outside the 40-drug ontology,
        # abort and return [] to prevent false half-ingredient links (e.g., COAPROVEL -> HCTZ only)
        if not matched_id:
            return []

        found_ids.add(matched_id)

    # Prevent linking non-codeine drugs to DRUG_11
    if not has_cod:
        found_ids = {d for d in found_ids if not d.startswith("DRUG_11_")}

    return sorted(found_ids)


def main():
    parser = argparse.ArgumentParser(
        description="Deterministic extraction of MIPH nomenclature relations (CONTIENT & EQUIVALENT_DE)"
    )
    parser.add_argument("--chunks", default="data/chunks.jsonl", help="Path to chunks.jsonl")
    parser.add_argument("--entities", default="data/entities.csv", help="Path to entities.csv")
    parser.add_argument(
        "--out", default="data/graph/triples_nomenclature.jsonl", help="Output JSONL file path"
    )
    args = parser.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canonical_drugs = load_canonical_drugs(Path(args.entities))

    miph_records = []
    with Path(args.chunks).open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            if (
                rec.get("source_name") == "MIPH nomenclature"
                or "miph" in str(rec.get("chunk_id", "")).lower()
            ):
                miph_records.append(rec)

    triples = []
    seen_contient = set()
    groups = defaultdict(list)

    for rec in miph_records:
        brand = (rec.get("brand") or "").strip()
        dci = (rec.get("dci") or rec.get("drug") or "").strip()
        if not brand or not dci:
            continue

        brand_id = f"BRAND_{slugify(brand, preserve_plus=True)}"
        matched_drug_ids = resolve_all_canonical_drug_ids(
            brand_id, rec.get("catalogue_dci"), dci, canonical_drugs
        )
        if not matched_drug_ids:
            continue

        chunk_id = rec["chunk_id"]
        source = rec.get("source_name", "MIPH nomenclature")
        tier = int(rec.get("tier", 2))
        version_date = str(rec.get("version_date", ""))

        text = rec.get("text", "")
        citation_candidate = f"NOM DE MARQUE: {brand}"
        if citation_candidate not in text:
            citation_candidate = brand

        # 1. Extract CONTIENT relations
        for canonical_drug_id in matched_drug_ids:
            key_c = (brand_id, canonical_drug_id)
            if key_c not in seen_contient:
                seen_contient.add(key_c)
                triples.append(
                    {
                        "subject": brand_id,
                        "predicate": "CONTIENT",
                        "object": canonical_drug_id,
                        "chunk_id": chunk_id,
                        "source": source,
                        "tier": tier,
                        "version_date": version_date,
                        "citation": citation_candidate,
                        "niveau": "",
                        "extractor": "P4_nomenclature",
                        "model": "deterministic",
                    }
                )

        # Group by full normalized DCI + dosage form + strength for accurate EQUIVALENT_DE
        dci_norm = "+".join(matched_drug_ids)
        form_norm = slugify(rec.get("form", ""))
        strength_norm = slugify(rec.get("strength", ""))
        groups[(dci_norm, form_norm, strength_norm)].append((brand_id, rec, citation_candidate))

    # 2. Extract EQUIVALENT_DE relation (Generic GE -> Reference RE)
    seen_equiv = set()
    for _group_key, items in groups.items():
        refs = [
            item for item in items if str(item[1].get("product_type", "")).strip().upper() == "RE"
        ]
        gens = [
            item for item in items if str(item[1].get("product_type", "")).strip().upper() == "GE"
        ]
        if not refs or not gens:
            continue

        ref_brand_id, _, _ = refs[0]
        for gen_brand_id, gen_rec, gen_cit in gens:
            if gen_brand_id == ref_brand_id:
                continue
            key_e = (gen_brand_id, ref_brand_id)
            if key_e in seen_equiv:
                continue
            seen_equiv.add(key_e)
            triples.append(
                {
                    "subject": gen_brand_id,
                    "predicate": "EQUIVALENT_DE",
                    "object": ref_brand_id,
                    "chunk_id": gen_rec["chunk_id"],
                    "source": gen_rec.get("source_name", "MIPH nomenclature"),
                    "tier": int(gen_rec.get("tier", 2)),
                    "version_date": str(gen_rec.get("version_date", "")),
                    "citation": gen_cit,
                    "niveau": "",
                    "extractor": "P4_nomenclature",
                    "model": "deterministic",
                }
            )

    with out_path.open("w", encoding="utf-8") as f:
        for t in triples:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")

    n_contient = sum(1 for t in triples if t["predicate"] == "CONTIENT")
    n_equiv = sum(1 for t in triples if t["predicate"] == "EQUIVALENT_DE")
    print(f"Total MIPH chunks read  : {len(miph_records)}")
    print(f"Total triples generated : {len(triples)} (CONTIENT: {n_contient}, EQUIVALENT_DE: {n_equiv})")
    print(f"Saved output to         : {out_path}")


if __name__ == "__main__":
    main()
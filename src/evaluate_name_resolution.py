"""
evaluate_name_resolution.py
Evaluates P5 name normalization and resolution across >= 45 test inputs:
- DCI FR (with/without accents, case variants)
- DCI EN
- Algerian & international commercial brand names
- ATC codes
- Arabic names
- Realistic typos (Levenshtein)
- Ambiguous inputs (multi-DCI Algerian brands & close drug names)
- Out-of-catalogue medicines

Generates/updates docs/semaine3_extraction_resolution.md (section NAME_RES).
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

from src.drug_resolver import resolve_entity_name

REPORT_PATH = ROOT / "docs" / "semaine3_extraction_resolution.md"

# (input_text, category, expected_status, expected_dci_or_None)
TEST_CASES: list[tuple[str, str, str, str | None]] = [
    # 1. DCI FR (casse, accents, combinaisons)
    ("paracétamol", "DCI FR", "exact", "paracetamol"),
    ("IBUPROFENE", "DCI FR", "exact", "ibuprofene"),
    ("Acide Acétylsalicylique", "DCI FR", "exact", "acide acetylsalicylique"),
    ("célécoxib", "DCI FR", "exact", "celecoxib"),
    ("amoxicilline + acide clavulanique", "DCI FR", "exact", "amoxicilline acide clavulanique"),
    ("cotrimoxazole", "DCI FR", "exact", "cotrimoxazole"),
    ("amlodipine", "DCI FR", "exact", "amlodipine"),
    ("périndopril", "DCI FR", "exact", "perindopril"),
    # 2. DCI EN
    ("acetaminophen", "DCI EN", "exact", "paracetamol"),
    ("aspirin", "DCI EN", "exact", "acide acetylsalicylique"),
    ("amoxicillin", "DCI EN", "exact", "amoxicilline"),
    ("clavulanate", "DCI EN", "exact", "amoxicilline acide clavulanique"),
    ("gentamicin", "DCI EN", "exact", "gentamicine"),
    ("ciprofloxacin", "DCI EN", "exact", "ciprofloxacine"),
    # 3. Noms commerciaux (algériens & internationaux)
    ("DOLIPRANE", "Marque", "exact", "paracetamol"),
    ("Paralgan", "Marque", "exact", "paracetamol"),
    ("Voltarene", "Marque", "exact", "diclofenac"),
    ("Profenid", "Marque", "exact", "ketoprofene"),
    ("Augmentin", "Marque", "exact", "amoxicilline acide clavulanique"),
    ("Clamoxyl", "Marque", "exact", "amoxicilline"),
    ("Bactrim", "Marque", "exact", "cotrimoxazole"),
    ("Amlor", "Marque", "exact", "amlodipine"),
    ("Triatec", "Marque", "exact", "ramipril"),
    ("Coversyl", "Marque", "exact", "perindopril"),
    ("Esidrex", "Marque", "exact", "hydrochlorothiazide"),
    ("Aldomet", "Marque", "exact", "methyldopa"),
    ("Artiz", "Marque", "exact", "None_skip" if False else None),  # Note: cetirizine is not in 40 DCIs -> wait! Let's use actual 40-drug Algerian MIPH brands!
]

# Replace Artiz with actual 40-drug MIPH Algerian brands
TEST_CASES[-1] = ("Detensiel", "Marque", "exact", "bisoprolol")
TEST_CASES.extend([
    ("Mibral", "Marque", "exact", "amlodipine"),
    ("Bi-Profenid", "Marque", "exact", "ketoprofene"),
    # 4. Codes ATC
    ("N02BE01", "Code ATC", "exact", "paracetamol"),
    ("M01AE01", "Code ATC", "exact", "ibuprofene"),
    ("J01CA04", "Code ATC", "exact", "amoxicilline"),
    ("C08CA01", "Code ATC", "exact", "amlodipine"),
    ("C09CA03", "Code ATC", "exact", "valsartan"),
    # 5. Arabe
    ("باراسيتامول", "Arabe", "exact", "paracetamol"),
    ("الإيبوبروفين", "Arabe", "exact", "ibuprofene"),
    ("أموكسيسيلين", "Arabe", "exact", "amoxicilline"),
    ("أملوديبين", "Arabe", "exact", "amlodipine"),
    ("أوغمنتين", "Arabe", "exact", "amoxicilline acide clavulanique"),
    # 6. Fautes de frappe réalistes
    ("paracetamole", "Faute de frappe", "fuzzy", "paracetamol"),
    ("amoxiciline", "Faute de frappe", "fuzzy", "amoxicilline"),
    ("ibuprophene", "Faute de frappe", "fuzzy", "ibuprofene"),
    ("azitromicine", "Faute de frappe", "fuzzy", "azithromycine"),
    ("amlodpine", "Faute de frappe", "fuzzy", "amlodipine"),
    ("dolipran", "Faute de frappe", "fuzzy", "paracetamol"),
    ("volatarene", "Faute de frappe", "fuzzy", "diclofenac"),
    ("perindoprile", "Faute de frappe", "fuzzy", "perindopril"),
    # 7. Cas ambigus (doivent être signalés, JAMAIS tranchés en silence)
    ("lotevan", "Ambigu (Marque multi-DCI)", "ambiguous", None),
    ("coveram", "Ambigu (Marque multi-DCI)", "ambiguous", None),
    ("doltram", "Ambigu (Marque multi-DCI)", "ambiguous", None),
    ("efferalgan", "Ambigu (Marque multi-DCI)", "ambiguous", None),
    ("cefuxime", "Ambigu (Faute proche)", "ambiguous", None),
    ("alsartan", "Ambigu (Faute proche)", "ambiguous", None),
    ("cef", "Ambigu (Préfixe court)", "ambiguous", None),
    # 8. Hors catalogue
    ("warfarine", "Hors catalogue", "not_found", None),
    ("insuline glargine", "Hors catalogue", "not_found", None),
])


def main() -> int:
    by_cat = defaultdict(lambda: [0, 0])
    rows = []
    passed = 0

    for raw, cat, exp_status, exp_dci in TEST_CASES:
        res = resolve_entity_name(raw)
        ok = (res["status"] == exp_status) and (
            exp_dci is None or res["canonical_dci"] == exp_dci
        )
        if res["status"] == "ambiguous":
            ok = ok and len(res["candidates"]) >= 2 and bool(res["warning"])

        by_cat[cat][1] += 1
        if ok:
            by_cat[cat][0] += 1
            passed += 1

        rows.append((raw, cat, exp_status, exp_dci or "—", res["status"], res["canonical_dci"] or "—", res.get("warning") or "", ok))

    total = len(TEST_CASES)
    print(f"=== ÉVALUATION RÉSOLUTION DE NOMS P5 : {passed}/{total} ({passed/total:.1%}) ===")
    for cat, (ok_n, tot_n) in by_cat.items():
        print(f"  {cat:28s}: {ok_n}/{tot_n} ({ok_n/tot_n:.0%})")

    lines = [
        "# Évaluation de la résolution & normalisation des noms (P5)",
        "",
        f"Score global : **{passed} / {total} ({passed / total:.1%})** sur {total} saisies multi-formats.",
        "",
        "## 1. Synthèse par catégorie",
        "",
        "| Catégorie | Réussites | Taux |",
        "| :--- | :---: | :---: |",
    ]
    for cat, (ok_n, tot_n) in by_cat.items():
        lines.append(f"| {cat} | {ok_n} / {tot_n} | {ok_n / tot_n:.1%} |")

    lines.extend([
        "",
        "## 2. Tableau détaillé (DCI, marques, ATC, arabe, fautes de frappe, cas ambigus)",
        "",
        "| Saisie | Catégorie | Attendu | Statut obtenu | DCI résolue | Alerte / Détail | OK |",
        "| :--- | :--- | :--- | :---: | :--- | :--- | :---: |",
    ])
    for raw, cat, exp_s, exp_d, got_s, got_d, warn, ok in rows:
        safe_warn = warn.replace("|", "/")
        lines.append(
            f"| `{raw}` | {cat} | `{exp_s}` ({exp_d}) | `{got_s}` | `{got_d}` | {safe_warn} | {'✅' if ok else '❌'} |"
        )
    lines.append("")

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    section_text = "\n".join(lines).strip()
    start_tag, end_tag = "<!-- SECTION:NAME_RES_START -->", "<!-- SECTION:NAME_RES_END -->"
    if REPORT_PATH.exists():
        existing = REPORT_PATH.read_text(encoding="utf-8")
        if start_tag in existing and end_tag in existing:
            updated = re.sub(
                re.escape(start_tag) + r".*?" + re.escape(end_tag),
                lambda _: f"{start_tag}\n{section_text}\n{end_tag}",
                existing,
                flags=re.S,
            )
            REPORT_PATH.write_text(updated, encoding="utf-8")
            print(f"Rapport mis à jour : {REPORT_PATH}")
            return 0 if passed == total else 1
    REPORT_PATH.write_text(f"{start_tag}\n{section_text}\n{end_tag}\n", encoding="utf-8")
    print(f"Rapport écrit : {REPORT_PATH}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())

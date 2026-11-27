"""Donnees FICTIVES pour tester le moteur avant l'arrivee des fichiers de l'equipe.

Les niveaux d'interaction et les citations ci-dessous sont inventes pour les tests :
ils ne doivent jamais etre repris comme information medicale.

    python tests/sample_data.py        # ecrit data/graph/sample_triples.jsonl et sample_chunks.jsonl
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ids import med_id, triple_id  # noqa: E402

CHUNKS = {
    "nom_0001": "MARQUE-A | PARACETAMOL | 500 mg | comprime | voie orale",
    "nom_0002": "MARQUE-B | PARACETAMOL | 500 mg | comprime | voie orale",
    "ansm_p01_b1": "IBUPROFENE + METHOTREXATE : association deconseillee (test fictif)",
    "ansm_p01_b2": "METHOTREXATE + IBUPROFENE : precaution d'emploi (test fictif)",
    "dm_los_s1": "1 INDICATIONS AND USAGE  Losartan is indicated for the treatment of hypertension.",
    "ema_los_s41": "4.1 Therapeutic indications  Treatment of essential hypertension in adults.",
    "dm_los_s4": "4 CONTRAINDICATIONS  Do not use in patients who are hypersensitive to any component.",
    "ansm_p02_b1": "IBUPROFENE : classe des anti-inflammatoires non steroidiens (test fictif)",
}

MARQUE_A = med_id("MARQUE-A", "500 mg", "comprime")
MARQUE_B = med_id("MARQUE-B", "500 mg", "comprime")


def mk(subject, predicate, obj, chunk_id, citation, *, source="ANSM", tier=3,
       niveau="", population="", method="rule", extractor="P3", model="", lang="fr",
       version_date="2025-06-01", section="page 1"):
    """Fabrique un triplet complet. subject/obj = (id, type, label)."""
    t = {
        "triple_id": "",
        "subject_id": subject[0], "subject_type": subject[1], "subject_label": subject[2],
        "predicate": predicate,
        "object_id": obj[0], "object_type": obj[1], "object_label": obj[2],
        "niveau": niveau, "population": population, "medicament": "",
        "chunk_id": chunk_id, "source_name": source, "tier": tier,
        "url": f"https://example.org/{chunk_id}",
        "version_date": version_date, "collected": "2026-11-10",
        "section": section, "language": lang, "citation": citation,
        "method": method, "extractor": extractor, "model": model,
    }
    t["triple_id"] = triple_id(subject[0], predicate, obj[0], chunk_id, citation)
    return t


S_IBU = ("sub:ibuprofene", "Substance", "ibuprofene")
S_MTX = ("sub:methotrexate", "Substance", "methotrexate")
S_PARA = ("sub:paracetamol", "Substance", "paracetamol")
S_LOS = ("sub:losartan", "Substance", "losartan")
C_AINS = ("cls:ansm_ains", "Classe", "AINS")
IND_HTA = ("ind:hypertension", "Indication", "hypertension")
CI_HYPER = ("ci:hypersensibilite", "ContreIndication", "hypersensibilite")


def valid_triples():
    ibu_mtx_1 = mk(S_IBU, "INTERAGIT_AVEC", S_MTX, "ansm_p01_b1",
                   "IBUPROFENE + METHOTREXATE : association deconseillee",
                   niveau="association_deconseillee")
    return [
        mk((MARQUE_A, "Medicament", "MARQUE-A"), "CONTIENT", S_PARA, "nom_0001",
           "MARQUE-A | PARACETAMOL | 500 mg", source="Nomenclature", tier=1,
           method="table", extractor="P2", lang="fr"),
        mk((MARQUE_B, "Medicament", "MARQUE-B"), "CONTIENT", S_PARA, "nom_0002",
           "MARQUE-B | PARACETAMOL | 500 mg", source="Nomenclature", tier=1,
           method="table", extractor="P2"),
        # equivalents ecrits "a l'envers" : le moteur doit les remettre dans le sens canonique
        mk((MARQUE_B, "Medicament", "MARQUE-B"), "EQUIVALENT_DE",
           (MARQUE_A, "Medicament", "MARQUE-A"), "nom_0002",
           "MARQUE-B | PARACETAMOL | 500 mg", source="Nomenclature", tier=1,
           method="table", extractor="P2"),
        ibu_mtx_1,
        dict(ibu_mtx_1),  # doublon exact
        # miroir (methotrexate -> ibuprofene) avec un AUTRE niveau : conflit a conserver
        mk(S_MTX, "INTERAGIT_AVEC", S_IBU, "ansm_p01_b2",
           "METHOTREXATE + IBUPROFENE : precaution d'emploi", niveau="precaution_emploi"),
        mk(S_IBU, "MEMBRE_DE", C_AINS, "ansm_p02_b1",
           "IBUPROFENE : classe des anti-inflammatoires non steroidiens"),
        # meme fait, deux sources (DailyMed + EMA) -> un fait, deux preuves
        mk(S_LOS, "A_POUR_INDICATION", IND_HTA, "dm_los_s1",
           "Losartan is indicated for the treatment of hypertension.",
           source="DailyMed", tier=3, method="llm", extractor="P5",
           model="openai/gpt-oss-120b", lang="en", section="1 INDICATIONS AND USAGE"),
        mk(S_LOS, "A_POUR_INDICATION", IND_HTA, "ema_los_s41",
           "Treatment of essential hypertension in adults.",
           source="EMA", tier=3, method="llm", extractor="P5",
           model="openai/gpt-oss-120b", lang="en", section="4.1"),
        mk(S_LOS, "A_POUR_CONTRE_INDICATION", CI_HYPER, "dm_los_s4",
           "Do not use in patients who are hypersensitive to any component.",
           source="DailyMed", tier=3, method="llm", extractor="P5",
           model="openai/gpt-oss-120b", lang="en", section="4 CONTRAINDICATIONS"),
    ]


def invalid_triples():
    """Chaque triplet ci-dessous doit etre rejete (la cle donne la raison attendue)."""
    base = dict(valid_triples()[3])

    def variant(**kw):
        t = dict(base)
        t.update(kw)
        return t

    return {
        "niveau manquant": variant(niveau=""),
        "niveau invalide": variant(niveau="grave"),
        "type de sujet": variant(predicate="CONTIENT"),
        "tier hors plage": variant(tier=7),
        "citation vide": variant(citation=""),
        "citation absente du chunk": variant(citation="phrase inventee qui n'est pas dans le chunk"),
        "llm sans model": variant(method="llm", model=""),
        "date invalide": variant(version_date="15/06/2025"),
        "sujet = objet": variant(object_id=base["subject_id"]),
    }


def write_sample(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "sample_triples.jsonl", "w", encoding="utf-8") as f:
        for t in valid_triples():
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
        for t in invalid_triples().values():
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
        f.write("ceci n'est pas du JSON\n")
    with open(out / "sample_chunks.jsonl", "w", encoding="utf-8") as f:
        for cid, text in CHUNKS.items():
            f.write(json.dumps({"chunk_id": cid, "text": text}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    write_sample(Path(__file__).resolve().parents[1] / "data" / "graph")
    print("Fichiers de test ecrits dans data/graph/")
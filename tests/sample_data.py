"""Donnees FICTIVES pour tester le moteur avant l'arrivee des fichiers de l'equipe.

Les niveaux d'interaction et les citations ci-dessous sont inventes pour les tests :
ils ne doivent jamais etre repris comme information medicale.

    python tests/sample_data.py        # ecrit data/graph/sample_triples.jsonl et sample_chunks.jsonl
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from ids import brand_id, drug_id, make_id  # noqa: E402

PARA = drug_id(1, "paracetamol")
IBU = drug_id(2, "ibuprofene")
ASA = drug_id(5, "acide acetylsalicylique")
LOS = drug_id(21, "losartan")
MARQUE_A = brand_id("MARQUE-A", "500 mg", "comprime", "TEST-REG-A")
MARQUE_B = brand_id("MARQUE-B", "500 mg", "comprime", "TEST-REG-B")
AINS = make_id("CLS", "AINS")
HTA = make_id("IND", "hypertension")
HYPER = make_id("CI", "hypersensibilite")

CHUNKS = {
    "nom_0001": {
        "text": "MARQUE-A | PARACETAMOL | 500 mg | comprime | voie orale",
        "source_name": "Nomenclature",
        "tier": 2,
        "version_date": "2025-06-01"
    },
    "nom_0002": {
        "text": "MARQUE-B | PARACETAMOL | 500 mg | comprime | voie orale",
        "source_name": "Nomenclature",
        "tier": 2,
        "version_date": "2025-06-01"
    },
    "ansm_p01_b1": {
        "text": "IBUPROFENE + ACIDE ACETYLSALICYLIQUE : association deconseillee (test fictif)",
        "source_name": "ANSM",
        "tier": 3,
        "version_date": "2025-06-01"
    },
    "ansm_p01_b2": {
        "text": "ACIDE ACETYLSALICYLIQUE + IBUPROFENE : precaution d'emploi (test fictif)",
        "source_name": "ANSM",
        "tier": 3,
        "version_date": "2025-06-01"
    },
    "ansm_p02_b1": {
        "text": "IBUPROFENE : classe des anti-inflammatoires non steroidiens (test fictif)",
        "source_name": "ANSM",
        "tier": 3,
        "version_date": "2025-06-01"
    },
    "dm_los_s1": {
        "text": "1 INDICATIONS AND USAGE  Losartan is indicated for the treatment of hypertension.",
        "source_name": "DailyMed",
        "tier": 3,
        "version_date": "2025-06-01"
    },
    "ema_los_s41": {
        "text": "4.1 Therapeutic indications  Treatment of essential hypertension in adults.",
        "source_name": "EMA",
        "tier": 3,
        "version_date": "2025-06-01"
    },
    "dm_los_s4": {
        "text": "4 CONTRAINDICATIONS  Do not use in patients who are hypersensitive to any component.",
        "source_name": "DailyMed",
        "tier": 3,
        "version_date": "2025-06-01"
    },
}


def mk(subject, predicate, obj, chunk_id, citation, *, source="ANSM", tier=3,
       version_date="2025-06-01", niveau="", **extra):
    """Triplet au format commun : 8 champs dans l'ordre, puis niveau."""
    t = {"subject": subject, "predicate": predicate, "object": obj,
         "chunk_id": chunk_id, "source": source, "tier": tier,
         "version_date": version_date, "citation": citation, "niveau": niveau}
    t.update(extra)
    return t


def valid_triples():
    ibu_asa_1 = mk(IBU, "INTERAGIT_AVEC", ASA, "ansm_p01_b1",
                   "IBUPROFENE + ACIDE ACETYLSALICYLIQUE : association deconseillee",
                   niveau="association_deconseillee", extractor="P3")
    return [
        mk(MARQUE_A, "CONTIENT", PARA, "nom_0001", "MARQUE-A | PARACETAMOL | 500 mg",
           source="Nomenclature", tier=2, extractor="P2"),
        mk(MARQUE_B, "CONTIENT", PARA, "nom_0002", "MARQUE-B | PARACETAMOL | 500 mg",
           source="Nomenclature", tier=2, extractor="P2"),
        # equivalents ecrits "a l'envers" : le moteur doit les remettre dans le sens canonique
        mk(MARQUE_B, "EQUIVALENT_DE", MARQUE_A, "nom_0002", "MARQUE-B | PARACETAMOL | 500 mg",
           source="Nomenclature", tier=2, extractor="P2"),
        ibu_asa_1,
        dict(ibu_asa_1),  # doublon exact
        # miroir (ASA -> IBU) avec un AUTRE niveau : conflit a conserver
        mk(ASA, "INTERAGIT_AVEC", IBU, "ansm_p01_b2",
           "ACIDE ACETYLSALICYLIQUE + IBUPROFENE : precaution d'emploi",
           niveau="precaution_emploi", extractor="P3"),
        mk(IBU, "MEMBRE_DE", AINS, "ansm_p02_b1",
           "IBUPROFENE : classe des anti-inflammatoires non steroidiens", extractor="P3"),
        # meme fait, deux sources (DailyMed + EMA) -> un fait, deux preuves
        mk(LOS, "TRAITE", HTA, "dm_los_s1",
           "Losartan is indicated for the treatment of hypertension.",
           source="DailyMed", tier=3, extractor="P5", model="openai/gpt-oss-120b"),
        mk(LOS, "TRAITE", HTA, "ema_los_s41", "Treatment of essential hypertension in adults.",
           source="EMA", tier=3, extractor="P5", model="openai/gpt-oss-120b"),
        mk(LOS, "CONTRE_INDIQUE_DANS", HYPER, "dm_los_s4",
           "Do not use in patients who are hypersensitive to any component.",
           source="DailyMed", tier=3, extractor="P5", model="openai/gpt-oss-120b"),
    ]


def invalid_triples():
    """Chaque triplet ci-dessous doit etre rejete (la cle donne la raison attendue)."""
    base = dict(valid_triples()[3])  # une interaction valide

    def variant(**kw):
        t = dict(base)
        t.update(kw)
        return t

    return {
        "niveau manquant": variant(niveau=""),
        "niveau invalide": variant(niveau="grave"),
        "ancien predicat": variant(predicate="A_POUR_INDICATION"),
        "type d'objet": mk(LOS, "TRAITE", HYPER, "dm_los_s4", "Do not use in patients"),
        "numero DRUG hors 01-40": variant(subject="DRUG_99_inconnu"),
        "prefixe inconnu": variant(subject="XYZ_ibuprofene"),
        "tier hors plage": variant(tier=7),
        "citation vide": variant(citation=""),
        "citation absente du chunk": variant(citation="phrase inventee qui n'est pas dans le chunk"),
        "date invalide": variant(version_date="15/06/2025"),
        "sujet = objet": variant(object=base["subject"]),
        "niveau sur autre relation": mk(LOS, "TRAITE", HTA, "dm_los_s1",
                                        "Losartan is indicated for the treatment of hypertension.",
                                        niveau="precaution_emploi"),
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
        for cid, chunk in CHUNKS.items():
            f.write(
                json.dumps(
                    {"chunk_id": cid, **chunk},
                    ensure_ascii=False
                ) + "\n"
            )


if __name__ == "__main__":
    write_sample(Path(__file__).resolve().parents[1] / "data" / "graph")
    print("Fichiers de test ecrits dans data/graph/")
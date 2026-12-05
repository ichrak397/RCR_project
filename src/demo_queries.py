
import json
from pathlib import Path
from collections import defaultdict

# Charger les triplets du graphe final
DATA_PATH = Path("data/graph/fusion_finale/triples.jsonl")


def load_triples():
    triples = []

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                triples.append(json.loads(line))

    return triples


triples = load_triples()


def show_results(title, results):
    print("\n" + "=" * 60)
    print(title)
    print("=" * 60)

    if not results:
        print("Aucun résultat trouvé dans le graphe.")
        return

    for t in results:
        print(f"Relation : {t['subject']} --{t['predicate']}--> {t['object']}")
        print(f"Source : {t.get('source', 'N/A')}")
        print(f"Tier : {t.get('tier', 'N/A')}")
        print(f"Citation : {t.get('citation', 'N/A')}")
        print("-" * 40)


# REQUETE 1 : Lister les substances
def query_1():
    substances = set()

    for t in triples:
        for entity in [t["subject"], t["object"]]:
            if entity.startswith("DRUG_"):
                substances.add(entity)

    print("\n1. Liste des substances")
    for substance in sorted(substances):
        print("-", substance)

    print("Total :", len(substances))


# REQUETE 2 : Trouver les classes d'une substance
def query_2(drug_id):
    results = [
        t for t in triples
        if t["subject"] == drug_id
        and t["predicate"] == "MEMBRE_DE"
    ]

    show_results(f"2. Classes de {drug_id}", results)


# REQUETE 3 : Trouver les indications d'une substance
def query_3(drug_id):
    results = [
        t for t in triples
        if t["subject"] == drug_id
        and t["predicate"] == "TRAITE"
    ]

    show_results(f"3. Indications de {drug_id}", results)


# REQUETE 4 : Trouver les contre-indications d'une substance
def query_4(drug_id):
    results = [
        t for t in triples
        if t["subject"] == drug_id
        and t["predicate"] == "CONTRE_INDIQUE_DANS"
    ]

    show_results(f"4. Contre-indications de {drug_id}", results)


# REQUETE 5 : Trouver les interactions d'une substance
def query_5(drug_id):
    results = [
        t for t in triples
        if t["predicate"] == "INTERAGIT_AVEC"
        and (t["subject"] == drug_id or t["object"] == drug_id)
    ]

    print(f"\n5. Interactions de {drug_id}")
    print("=" * 60)

    if not results:
        print("Aucune interaction trouvée dans le graphe.")
        print("Cela ne signifie pas une absence de risque.")
        return

    for t in results:
        other_drug = (
            t["object"] if t["subject"] == drug_id
            else t["subject"]
        )

        print("Autre substance :", other_drug)
        print("Niveau :", t.get("niveau", "Non renseigné"))
        print("Source :", t.get("source", "N/A"))
        print("Citation :", t.get("citation", "N/A"))
        print("-" * 40)
print("\n=== Interactions disponibles dans le graphe ===")

for t in triples:
    if t["predicate"] == "INTERAGIT_AVEC":
        print(
            t["subject"],
            "--INTERAGIT_AVEC-->",
            t["object"],
            "| Niveau:", t.get("niveau")
        )

# Exécution des 5 requêtes
if __name__ == "__main__":

    print("Nombre total de triplets :", len(triples))

    query_1()

    drug = "DRUG_39_spironolactone"

    query_2(drug)
    query_3(drug)
    query_4(drug)
    query_5(drug)

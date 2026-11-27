"""Moteur de graphe Pharmeazor (semaine 3) - NetworkX.

Pipeline :
    load_triples()  ->  dedupe_triples()  ->  build_graph()  ->  export_graph()

Regles de l'ontologie (docs/ontology.md) appliquees ici :
  - aucun triplet sans preuve (chunk_id, source, tier, version_date, citation) ;
  - INTERAGIT_AVEC exige un `niveau` valide, jamais perdu ;
  - relations symetriques stockees dans un seul sens (subject_id < object_id) ;
  - l'absence de relation ne veut jamais dire "sans risque".

Usage en ligne de commande (depuis la racine du depot) :
    python src/graph_engine.py data/graph/*.jsonl --entities data/entities.csv \
        --chunks data/chunks.jsonl --out data/graph/out
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

try:
    from src.ids import SYMMETRIC, triple_id
except ImportError:  # execution directe : python src/graph_engine.py
    from ids import SYMMETRIC, triple_id

# --------------------------------------------------------------------------
# Ontologie (miroir de docs/ontology.md - a garder synchronise)
# --------------------------------------------------------------------------
ENTITY_PREFIX = {
    "Medicament": "med",
    "Substance": "sub",
    "Classe": "cls",
    "Indication": "ind",
    "ContreIndication": "ci",
}

RELATIONS = {  # predicat -> (types de sujet, types d'objet)
    "CONTIENT": ({"Medicament"}, {"Substance"}),
    "EQUIVALENT_DE": ({"Medicament"}, {"Medicament"}),
    "INTERAGIT_AVEC": ({"Substance", "Classe"}, {"Substance", "Classe"}),
    "MEMBRE_DE": ({"Substance"}, {"Classe"}),
    "A_POUR_INDICATION": ({"Substance"}, {"Indication"}),
    "A_POUR_CONTRE_INDICATION": ({"Substance"}, {"ContreIndication"}),
}

# du plus grave (0) au plus leger (3)
LEVELS = [
    "contre_indication",
    "association_deconseillee",
    "precaution_emploi",
    "a_prendre_en_compte",
]
LEVEL_RANK = {lvl: i for i, lvl in enumerate(LEVELS)}

REQUIRED = [
    "triple_id", "subject_id", "subject_type", "subject_label",
    "predicate", "object_id", "object_type", "object_label",
    "chunk_id", "source_name", "tier", "url", "version_date", "collected",
    "section", "language", "citation", "method", "extractor",
]
METHODS = {"rule", "llm", "table"}
LANGUAGES = {"fr", "en"}
ID_RE = re.compile(r"^[a-z]+:[a-z0-9_]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

EVIDENCE_FIELDS = [
    "triple_id", "chunk_id", "source_name", "tier", "url", "version_date",
    "collected", "section", "language", "citation", "method", "extractor",
    "model", "medicament",
]


def norm_text(s: str) -> str:
    """Minuscules + espaces reduits (meme normalisation que evaluate.py)."""
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


# --------------------------------------------------------------------------
# 1. Normalisation et validation d'un triplet
# --------------------------------------------------------------------------
def canonicalize(t: dict) -> dict:
    """Copie du triplet ; relations symetriques mises dans le sens canonique."""
    t = {k: (v.strip() if isinstance(v, str) else v) for k, v in t.items()}
    if t.get("predicate") in SYMMETRIC and t.get("subject_id", "") > t.get("object_id", ""):
        for suffix in ("id", "type", "label"):
            t[f"subject_{suffix}"], t[f"object_{suffix}"] = (
                t.get(f"object_{suffix}"), t.get(f"subject_{suffix}"))
    return t


def validate_triple(t: dict, chunks: dict | None = None) -> list[str]:
    """Retourne la liste des erreurs (vide = triplet valide)."""
    errors = []

    for f in REQUIRED:
        v = t.get(f)
        if v is None or (isinstance(v, str) and not v.strip()):
            errors.append(f"champ manquant ou vide : {f}")
    if errors:  # inutile d'aller plus loin
        return errors

    pred = t["predicate"]
    if pred not in RELATIONS:
        return [f"predicat inconnu : {pred}"]
    s_types, o_types = RELATIONS[pred]

    if t["subject_type"] not in s_types:
        errors.append(f"{pred}: type de sujet invalide ({t['subject_type']})")
    if t["object_type"] not in o_types:
        errors.append(f"{pred}: type d'objet invalide ({t['object_type']})")

    for side in ("subject", "object"):
        _id, _type = t[f"{side}_id"], t[f"{side}_type"]
        if not ID_RE.match(_id):
            errors.append(f"{side}_id mal forme : {_id}")
        elif _type in ENTITY_PREFIX and _id.split(":")[0] != ENTITY_PREFIX[_type]:
            errors.append(f"{side}_id ({_id}) ne correspond pas au type {_type}")
    if t["subject_id"] == t["object_id"]:
        errors.append("sujet et objet identiques")

    niveau = (t.get("niveau") or "").strip()
    if pred == "INTERAGIT_AVEC":
        if not niveau:
            errors.append("INTERAGIT_AVEC sans niveau")
        elif niveau not in LEVEL_RANK:
            errors.append(f"niveau invalide : {niveau}")
    elif niveau:
        errors.append(f"niveau interdit pour {pred}")

    try:
        if not 1 <= int(t["tier"]) <= 4:
            errors.append(f"tier hors 1-4 : {t['tier']}")
    except (TypeError, ValueError):
        errors.append(f"tier non entier : {t['tier']}")

    for f in ("version_date", "collected"):
        if not DATE_RE.match(str(t[f])):
            errors.append(f"{f} doit etre AAAA-MM-JJ : {t[f]}")

    if t["language"] not in LANGUAGES:
        errors.append(f"language invalide : {t['language']}")
    if t["method"] not in METHODS:
        errors.append(f"method invalide : {t['method']}")
    elif t["method"] == "llm" and not (t.get("model") or "").strip():
        errors.append("method=llm sans model")

    # La citation doit se retrouver mot pour mot dans le chunk (si on a les chunks)
    if chunks is not None:
        text = chunks.get(t["chunk_id"])
        if text is None:
            errors.append(f"chunk introuvable : {t['chunk_id']}")
        elif norm_text(t["citation"]) not in norm_text(text):
            errors.append("citation absente du chunk")

    return errors


# --------------------------------------------------------------------------
# 2. Chargement JSONL
# --------------------------------------------------------------------------
def load_chunks(path) -> dict:
    """chunks.jsonl -> {chunk_id: text} (pour verifier les citations)."""
    chunks = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                c = json.loads(line)
                chunks[c["chunk_id"]] = c["text"]
    return chunks


def load_triples(paths, chunks: dict | None = None):
    """Lit un ou plusieurs fichiers JSONL.

    Retourne (valides, rejetes). Un triplet invalide n'arrete pas le chargement :
    il est ecarte avec la liste de ses erreurs, pour que chaque membre puisse corriger.
    """
    if isinstance(paths, (str, Path)):
        paths = [paths]
    valid, rejected = [], []
    for p in paths:
        p = Path(p)
        with open(p, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                    if not isinstance(raw, dict):
                        raise ValueError("la ligne n'est pas un objet JSON")
                except ValueError as e:
                    rejected.append({"file": p.name, "line": n,
                                     "errors": [f"JSON invalide : {e}"], "raw": line.strip()[:300]})
                    continue
                t = canonicalize(raw)
                errs = validate_triple(t, chunks)
                if errs:
                    rejected.append({"file": p.name, "line": n, "errors": errs, "raw": raw})
                    continue
                # triple_id recalcule : garantit un identifiant coherent entre membres
                t["triple_id"] = triple_id(t["subject_id"], t["predicate"], t["object_id"],
                                           t["chunk_id"], t["citation"])
                t["tier"] = int(t["tier"])
                t["_file"] = p.name
                valid.append(t)
    return valid, rejected


def load_entities(path) -> dict:
    """data/entities.csv (id,type,label,language,props_json) -> {id: attrs}."""
    ents = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            attrs = {"type": row["type"], "label": row.get("label", ""),
                     "language": row.get("language", "")}
            if row.get("props_json"):
                try:
                    attrs.update(json.loads(row["props_json"]))
                except ValueError:
                    pass
            ents[row["id"]] = attrs
    return ents


# --------------------------------------------------------------------------
# 3. Deduplication et traitement des repetitions
# --------------------------------------------------------------------------
def fact_key(t: dict) -> tuple:
    """Un fait = (sujet, predicat, objet, niveau, population).

    - le niveau fait partie de la cle : une meme paire avec deux niveaux ANSM
      differents donne DEUX faits (on ne perd jamais le niveau le plus grave) ;
    - la population aussi : "pediatric" et "adult" sont des faits distincts.
    """
    return (t["subject_id"], t["predicate"], t["object_id"],
            (t.get("niveau") or "").strip(), (t.get("population") or "").strip())


def dedupe_triples(triples: list[dict]):
    """Fusionne les triplets qui expriment le meme fait.

    - doublon exact (meme triple_id)            -> supprime
    - meme fait, preuves differentes            -> UN fait, preuves cumulees
    - miroir A->B / B->A                        -> deja ramene au meme sens par canonicalize()
    Retourne (faits, rapport).
    """
    facts: dict[tuple, dict] = {}
    seen_ids = set()
    exact_dupes = 0
    for t in triples:
        if t["triple_id"] in seen_ids:
            exact_dupes += 1
            continue
        seen_ids.add(t["triple_id"])

        k = fact_key(t)
        ev = {f: t.get(f, "") for f in EVIDENCE_FIELDS}
        if k not in facts:
            facts[k] = {
                "subject_id": t["subject_id"], "subject_type": t["subject_type"],
                "subject_label": t["subject_label"], "predicate": t["predicate"],
                "object_id": t["object_id"], "object_type": t["object_type"],
                "object_label": t["object_label"],
                "niveau": k[3], "population": k[4], "evidence": [ev],
            }
        else:
            facts[k]["evidence"].append(ev)

    # meme chunk + meme citation sous deux triple_id (ex. extracteurs differents) -> une preuve
    same_evidence = 0
    for fact in facts.values():
        uniq, seen = [], set()
        for ev in fact["evidence"]:
            sig = (ev["chunk_id"], norm_text(ev["citation"]))
            if sig in seen:
                same_evidence += 1
                continue
            seen.add(sig)
            uniq.append(ev)
        fact["evidence"] = sorted(uniq, key=lambda e: (e["tier"], e["source_name"], e["chunk_id"]))

    report = {
        "triplets_en_entree": len(triples),
        "doublons_exacts": exact_dupes,
        "preuves_identiques_fusionnees": same_evidence,
        "faits_uniques": len(facts),
    }
    return list(facts.values()), report


# --------------------------------------------------------------------------
# 4. Construction du graphe
# --------------------------------------------------------------------------
def edge_key(fact: dict) -> str:
    return "|".join([fact["predicate"], fact["niveau"], fact["population"]])


def build_graph(facts: list[dict], entities: dict | None = None) -> nx.MultiDiGraph:
    """Construit un MultiDiGraph : un arc par fait, preuves en attribut.

    MultiDiGraph car une meme paire peut porter plusieurs relations
    (ex. interaction a deux niveaux, ou CONTIENT + autre).
    Les relations symetriques sont stockees dans un seul sens.
    """
    G = nx.MultiDiGraph()
    label_conflicts = []

    def add_node(_id, _type, label):
        if _id in G:
            if G.nodes[_id]["type"] != _type:
                raise ValueError(f"type en conflit pour {_id}")
            if label and G.nodes[_id]["label"] and G.nodes[_id]["label"] != label:
                label_conflicts.append((_id, G.nodes[_id]["label"], label))
            return
        attrs = {"type": _type, "label": label}
        if entities and _id in entities:  # enrichissement depuis data/entities.csv
            extra = {k: v for k, v in entities[_id].items() if k not in ("type", "label")}
            attrs.update(extra)
            attrs["label"] = entities[_id].get("label") or label
        G.add_node(_id, **attrs)

    for f in facts:
        add_node(f["subject_id"], f["subject_type"], f["subject_label"])
        add_node(f["object_id"], f["object_type"], f["object_label"])
        ev = f["evidence"]
        G.add_edge(
            f["subject_id"], f["object_id"], key=edge_key(f),
            predicate=f["predicate"], niveau=f["niveau"], population=f["population"],
            symmetric=f["predicate"] in SYMMETRIC,
            evidence=ev, n_evidence=len(ev),
            best_tier=min(e["tier"] for e in ev),
            sources=sorted({e["source_name"] for e in ev}),
        )

    # Paires d'interactions avec plusieurs niveaux : on signale (et on garde tout)
    levels_by_pair = defaultdict(set)
    for u, v, d in G.edges(data=True):
        if d["predicate"] == "INTERAGIT_AVEC":
            levels_by_pair[(u, v)].add(d["niveau"])
    G.graph["interaction_conflicts"] = [
        {"pair": list(p), "niveaux": sorted(l, key=LEVEL_RANK.get)}
        for p, l in levels_by_pair.items() if len(l) > 1
    ]
    G.graph["label_conflicts"] = label_conflicts
    return G


def interaction_levels(G: nx.MultiDiGraph, a: str, b: str) -> list[str]:
    """Niveaux d'interaction connus entre a et b (sens indifferent), du plus grave au plus leger.

    Liste vide = AUCUNE interaction trouvee dans nos sources, pas 'sans risque'.
    """
    u, v = sorted([a, b])
    if not G.has_edge(u, v):
        return []
    levels = {d["niveau"] for d in G[u][v].values() if d["predicate"] == "INTERAGIT_AVEC"}
    return sorted(levels, key=LEVEL_RANK.get)


# --------------------------------------------------------------------------
# 5. Statistiques et export
# --------------------------------------------------------------------------
def graph_stats(G: nx.MultiDiGraph) -> dict:
    edges = list(G.edges(data=True))
    return {
        "noeuds": G.number_of_nodes(),
        "aretes": G.number_of_edges(),
        "noeuds_par_type": dict(Counter(d["type"] for _, d in G.nodes(data=True))),
        "aretes_par_relation": dict(Counter(d["predicate"] for _, _, d in edges)),
        "interactions_par_niveau": dict(Counter(
            d["niveau"] for _, _, d in edges if d["predicate"] == "INTERAGIT_AVEC")),
        "aretes_par_tier_max": dict(Counter(d["best_tier"] for _, _, d in edges)),
        "preuves_total": sum(d["n_evidence"] for _, _, d in edges),
        "noeuds_isoles": sum(1 for n in G if G.degree(n) == 0),
        "conflits_de_niveau": len(G.graph.get("interaction_conflicts", [])),
        "conflits_de_libelle": len(G.graph.get("label_conflicts", [])),
    }


def export_graph(G: nx.MultiDiGraph, out_dir) -> dict[str, Path]:
    """Ecrit graph.json (rechargeable), graph.graphml (Gephi), nodes.csv, edges.csv, stats.json."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}

    # JSON node-link : format complet, preuves comprises
    data = nx.node_link_data(G, edges="edges")
    paths["json"] = out / "graph.json"
    paths["json"].write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    # GraphML : n'accepte que des attributs simples -> listes serialisees en JSON
    H = nx.MultiDiGraph()
    for n, d in G.nodes(data=True):
        H.add_node(n, **{k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v)
                         for k, v in d.items()})
    for u, v, k, d in G.edges(keys=True, data=True):
        H.add_edge(u, v, key=k, **{
            kk: (json.dumps(vv, ensure_ascii=False) if isinstance(vv, (list, dict)) else vv)
            for kk, vv in d.items()})
    paths["graphml"] = out / "graph.graphml"
    nx.write_graphml(H, paths["graphml"])

    # CSV a plat : pratique pour le rapport et le controle a la main
    paths["nodes"] = out / "nodes.csv"
    with open(paths["nodes"], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "type", "label"])
        for n, d in G.nodes(data=True):
            w.writerow([n, d["type"], d["label"]])
    paths["edges"] = out / "edges.csv"
    with open(paths["edges"], "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["subject_id", "predicate", "object_id", "niveau", "population",
                    "n_evidence", "best_tier", "sources"])
        for u, v, d in G.edges(data=True):
            w.writerow([u, d["predicate"], v, d["niveau"], d["population"],
                        d["n_evidence"], d["best_tier"], ";".join(d["sources"])])

    paths["stats"] = out / "stats.json"
    stats = graph_stats(G)
    stats["interaction_conflicts"] = G.graph.get("interaction_conflicts", [])
    paths["stats"].write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return paths


def load_graph(json_path) -> nx.MultiDiGraph:
    """Recharge un graphe exporte par export_graph() (graph.json)."""
    data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    return nx.node_link_graph(data, directed=True, multigraph=True, edges="edges")


# --------------------------------------------------------------------------
# 6. Pipeline complet + CLI
# --------------------------------------------------------------------------
def build_from_files(paths, entities_path=None, chunks_path=None, out_dir=None):
    chunks = load_chunks(chunks_path) if chunks_path else None
    entities = load_entities(entities_path) if entities_path else None
    valid, rejected = load_triples(paths, chunks)
    facts, dedup_report = dedupe_triples(valid)
    G = build_graph(facts, entities)
    result = {"graph": G, "rejected": rejected, "dedup": dedup_report, "stats": graph_stats(G)}
    if out_dir:
        out = Path(out_dir)
        result["paths"] = export_graph(G, out)
        with open(out / "rejected_triples.jsonl", "w", encoding="utf-8") as f:
            for r in rejected:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="Construit le graphe Pharmeazor a partir de fichiers JSONL.")
    ap.add_argument("triples", nargs="+", help="fichiers triples_*.jsonl")
    ap.add_argument("--entities", help="data/entities.csv")
    ap.add_argument("--chunks", help="chunks.jsonl (verifie que chaque citation est dans son chunk)")
    ap.add_argument("--out", default="data/graph/out")
    a = ap.parse_args(argv)

    r = build_from_files(a.triples, a.entities, a.chunks, a.out)
    print("Deduplication :", json.dumps(r["dedup"], ensure_ascii=False))
    print("Statistiques  :", json.dumps(r["stats"], ensure_ascii=False, indent=2))
    print(f"Rejetes : {len(r['rejected'])} (voir {a.out}/rejected_triples.jsonl)")
    return 0 if not r["rejected"] else 1


if __name__ == "__main__":
    sys.exit(main())
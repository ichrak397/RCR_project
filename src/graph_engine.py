"""Moteur de graphe Pharmeazor (semaine 3) - NetworkX.

Pipeline :
    load_triples()  ->  dedupe_triples()  ->  build_graph()  ->  export_graph()

Regles de l'ontologie (docs/ontology.md) appliquees ici :
  - aucun triplet sans preuve (chunk_id, source, tier, version_date, citation) ;
  - INTERAGIT_AVEC exige un `niveau` valide, jamais perdu ;
  - relations symetriques stockees dans un seul sens (subject < object) ;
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
# Ontologie v1.1 (miroir de docs/ontology.md - a garder synchronise)
# Format d'un triplet : subject, predicate, object, chunk_id, source, tier,
#                       version_date, citation  (+ niveau pour INTERAGIT_AVEC)
# Le type d'une entite se deduit du prefixe de son identifiant.
# --------------------------------------------------------------------------
PREFIX_TYPE = {
    "DRUG": "Substance",
    "BRAND": "Medicament",
    "CLS": "Classe",
    "IND": "Indication",
    "CI": "ContreIndication",
    "EFF": "EffetIndesirable",
    "POP": "Population",
}
ID_PATTERNS = {
    "DRUG": re.compile(r"^DRUG_(0[1-9]|[1-3][0-9]|40)_[a-z0-9_]+$"),
    **{p: re.compile(rf"^{p}_[a-z0-9_]+$") for p in ("BRAND", "CLS", "IND", "CI", "EFF", "POP")},
}

RELATIONS = {  # predicat -> (types de sujet, types d'objet)
    "CONTIENT": ({"Medicament"}, {"Substance"}),
    "EQUIVALENT_DE": ({"Medicament"}, {"Medicament"}),
    "TRAITE": ({"Substance"}, {"Indication"}),
    "CONTRE_INDIQUE_DANS": ({"Substance"}, {"ContreIndication"}),
    "PROVOQUE": ({"Substance"}, {"EffetIndesirable"}),          # optionnel cette semaine
    "INTERAGIT_AVEC": ({"Substance", "Classe"}, {"Substance", "Classe"}),
    "PRECAUTION_CHEZ": ({"Substance"}, {"Population"}),          # optionnel cette semaine
    "MEMBRE_DE": ({"Substance"}, {"Classe"}),
}

# du plus grave (0) au plus leger (3)
LEVELS = [
    "contre_indication",
    "association_deconseillee",
    "precaution_emploi",
    "a_prendre_en_compte",
]
LEVEL_RANK = {lvl: i for i, lvl in enumerate(LEVELS)}

REQUIRED = ["subject", "predicate", "object", "chunk_id", "source", "tier",
            "version_date", "citation"]
OPTIONAL = ["niveau", "population", "extractor", "model"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

EVIDENCE_FIELDS = ["triple_id", "chunk_id", "source", "tier", "version_date",
                   "citation", "extractor", "model"]


def entity_type(entity_id: str) -> str | None:
    """'DRUG_13_amoxicilline' -> 'Substance' ; None si le prefixe est inconnu."""
    return PREFIX_TYPE.get(str(entity_id).split("_", 1)[0])


def default_label(entity_id: str) -> str:
    """Libelle de secours quand entities.csv ne le fournit pas."""
    parts = entity_id.split("_")
    if parts[0] == "DRUG" and len(parts) > 2:
        parts = parts[2:]
    else:
        parts = parts[1:]
    return " ".join(parts)


def norm_text(s: str) -> str:
    """Minuscules + espaces reduits (meme normalisation que evaluate.py)."""
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


# --------------------------------------------------------------------------
# 1. Normalisation et validation d'un triplet
# --------------------------------------------------------------------------
def canonicalize(t: dict) -> dict:
    """Copie du triplet ; relations symetriques mises dans le sens canonique."""
    t = {k: (v.strip() if isinstance(v, str) else v) for k, v in t.items()}
    if t.get("predicate") in SYMMETRIC and str(t.get("subject", "")) > str(t.get("object", "")):
        t["subject"], t["object"] = t["object"], t["subject"]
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

    for side, allowed in (("subject", s_types), ("object", o_types)):
        _id = t[side]
        prefix = str(_id).split("_", 1)[0]
        pattern = ID_PATTERNS.get(prefix)
        if pattern is None:
            errors.append(f"{side} : prefixe inconnu ({_id})")
        elif not pattern.match(_id):
            errors.append(f"{side} mal forme : {_id}")
        elif PREFIX_TYPE[prefix] not in allowed:
            errors.append(f"{pred}: type de {side} invalide ({PREFIX_TYPE[prefix]})")
    if t["subject"] == t["object"]:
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

    if not DATE_RE.match(str(t["version_date"])):
        errors.append(f"version_date doit etre AAAA-MM-JJ : {t['version_date']}")

    # La citation doit se retrouver mot pour mot dans le chunk (si on a les chunks)
    if chunks is not None:
        ch = chunks.get(t["chunk_id"])
        if ch is None:
            errors.append(f"chunk introuvable : {t['chunk_id']}")
        else:
            if norm_text(t["citation"]) not in norm_text(ch["text"]):
                errors.append("citation absente du chunk")
            if t["source"] != ch["source_name"]:
                errors.append(f"source differente du chunk : {t['source']} / {ch['source_name']}")
            if int(t["tier"]) != int(ch["tier"]):
                 errors.append(f"tier different du chunk : {t['tier']} / {ch['tier']}")
            if ch.get("version_date") and t["version_date"] != ch["version_date"]:
                 errors.append(f"version_date differente du chunk : {t['version_date']} / {ch['version_date']}")
 
    return errors


# --------------------------------------------------------------------------
# 2. Chargement JSONL
# --------------------------------------------------------------------------
def load_chunks(path) -> dict:
    """chunks.jsonl -> {chunk_id: {text, source_name, tier, version_date, collected}}"""
    keep = ("text", "source_name", "tier", "version_date", "collected")
    chunks = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                c = json.loads(line)
                chunks[c["chunk_id"]] = {k: c.get(k) for k in keep}
    return chunks


def evidence_from_chunk(chunk_id: str, chunks: dict) -> dict:
    """source / tier / version_date pris du chunk : les runners LLM les utilisent
    au lieu de laisser le modele les ecrire."""
    c = chunks[chunk_id]
    return {"chunk_id": chunk_id, "source": c["source_name"],
            "tier": c["tier"], "version_date": c["version_date"]}


def load_triples(paths, chunks: dict | None = None):
    """Lit un ou plusieurs fichiers JSONL au format commun (8 champs + niveau).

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
                t["tier"] = int(t["tier"])
                t["niveau"] = (t.get("niveau") or "").strip()
                t["population"] = (t.get("population") or "").strip()
                # identifiant de preuve calcule (jamais saisi a la main)
                t["triple_id"] = triple_id(t["subject"], t["predicate"], t["object"],
                                           t["chunk_id"], t["citation"])
                t["_file"] = p.name
                valid.append(t)
    return valid, rejected


def load_entities(path) -> dict:
    """data/entities.csv (drug_id,dci_fr,dci_en,brand_names,atc_code,therapeutic_class) -> {id: attrs}."""
    ents = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            _id = (row.get("drug_id") or row.get("id") or "").strip()
            if not _id:
                continue
            attrs = {"label": row.get("dci_fr") or row.get("label") or "", "language": "fr"}
            for k in ("dci_en", "brand_names", "atc_code", "therapeutic_class"):
                if row.get(k):
                    attrs[k] = row[k]
            ents[_id] = attrs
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
    return (t["subject"], t["predicate"], t["object"],
            (t.get("niveau") or "").strip(), (t.get("population") or "").strip())


def dedupe_triples(triples: list[dict]):
    """Fusionne les triplets qui expriment le meme fait.

    - doublon exact (meme preuve)               -> supprime
    - meme fait, preuves differentes            -> UN fait, preuves cumulees
    - miroir A->B / B->A                        -> deja ramene au meme sens par canonicalize()
    Retourne (faits, rapport).
    """
    facts: dict[tuple, dict] = {}
    seen_ids = set()
    exact_dupes = 0

    for t in triples:
        k = fact_key(t)
        duplicate_key = (t["triple_id"], k)

        if duplicate_key in seen_ids:
           exact_dupes += 1
           continue

        seen_ids.add(duplicate_key)
        ev = {f: t.get(f, "") for f in EVIDENCE_FIELDS}
        if k not in facts:
            facts[k] = {"subject": k[0], "predicate": k[1], "object": k[2],
                        "niveau": k[3], "population": k[4], "evidence": [ev]}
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
        fact["evidence"] = sorted(uniq, key=lambda e: (e["tier"], e["source"], e["chunk_id"]))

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
    (ex. interaction a deux niveaux). Les relations symetriques sont
    stockees dans un seul sens. Le type des noeuds vient du prefixe de l'ID ;
    le libelle vient de entities.csv, sinon de l'identifiant.
    """
    G = nx.MultiDiGraph()

    def add_node(_id):
        if _id in G:
            return
        attrs = {"type": entity_type(_id), "label": default_label(_id)}
        if _id.startswith("DRUG_"):
            attrs["drug_no"] = int(_id.split("_")[1])
        if entities and _id in entities:  # enrichissement depuis data/entities.csv
            attrs.update({k: v for k, v in entities[_id].items() if v not in ("", None)})
        G.add_node(_id, **attrs)

    for f in facts:
        add_node(f["subject"])
        add_node(f["object"])
        ev = f["evidence"]
        G.add_edge(
            f["subject"], f["object"], key=edge_key(f),
            predicate=f["predicate"], niveau=f["niveau"], population=f["population"],
            symmetric=f["predicate"] in SYMMETRIC,
            evidence=ev, n_evidence=len(ev),
            best_tier=min(e["tier"] for e in ev),
            sources=sorted({e["source"] for e in ev}),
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
# 4b. Traversees multi-etapes (Semaine 4 - P4)
# Contrat de sortie JSON unifie : {"rule": ..., "path": ..., "conclusion": ...}
# --------------------------------------------------------------------------
def _get_edges_between(G: nx.MultiDiGraph, u: str, v: str, predicate: str, symmetric: bool = False) -> list[dict]:
    """Recupere toutes les aretes d'un predicat donne entre u et v (et v->u si symetrique)."""
    found = []
    if G.has_edge(u, v):
        for d in G[u][v].values():
            if d.get("predicate") == predicate:
                found.append((u, v, d))
    if symmetric and u != v and G.has_edge(v, u):
        for d in G[v][u].values():
            if d.get("predicate") == predicate:
                found.append((v, u, d))
    return found


def _format_step(src: str, pred: str, dst: str, edge_data: dict) -> dict:
    """Formate une etape du chemin avec ses preuves et le niveau ANSM si present."""
    ev_list = edge_data.get("evidence") or []
    first_ev = ev_list[0] if ev_list else {}
    step = {
        "subject": src,
        "predicate": pred,
        "object": dst,
        "chunk_id": first_ev.get("chunk_id", ""),
        "source": first_ev.get("source", ""),
        "citation": first_ev.get("citation", ""),
    }
    if pred == "INTERAGIT_AVEC":
        step["niveau"] = edge_data.get("niveau", "")
    return step


def _dcis_of_brand(G: nx.MultiDiGraph, brand_id: str) -> list[tuple[str, dict]]:
    """Retourne [(dci_id, edge_data), ...] pour un medicament (BRAND_*)."""
    if not G.has_node(brand_id):
        return []
    dcis = []
    for _, target, d in G.out_edges(brand_id, data=True):
        if d.get("predicate") == "CONTIENT":
            dcis.append((target, d))
    return dcis


def traverse_2hop_brand_interactions(G: nx.MultiDiGraph, brand_id: str) -> list[dict]:
    """2 sauts :
    - Direct : BRAND -> CONTIENT -> DRUG -> INTERAGIT_AVEC -> TARGET
    - Via classe : BRAND -> CONTIENT -> DRUG -> MEMBRE_DE -> CLS -> INTERAGIT_AVEC -> TARGET
    """
    results = []
    for dci_id, edge_contient in _dcis_of_brand(G, brand_id):
        # 1) Interactions directes de la substance
        neighbors = set(G.successors(dci_id)) | set(G.predecessors(dci_id))
        for target_id in sorted(neighbors):
            for src, dst, edge_inter in _get_edges_between(G, dci_id, target_id, "INTERAGIT_AVEC", symmetric=True):
                niveau = edge_inter.get("niveau", "")
                results.append({
                    "rule": "2HOP_BRAND_INTERACTION",
                    "path": [
                        _format_step(brand_id, "CONTIENT", dci_id, edge_contient),
                        _format_step(src, "INTERAGIT_AVEC", dst, edge_inter),
                    ],
                    "conclusion": (
                        f"{brand_id} contient {dci_id}, qui interagit avec {target_id} "
                        f"(niveau ANSM : {niveau})."
                    ),
                })

        # 2) Interactions via la classe therapeutique de la substance
        for cls_id, edge_cls in _classes_of_dci(G, dci_id):
            cls_neighbors = set(G.successors(cls_id)) | set(G.predecessors(cls_id))
            for target_id in sorted(cls_neighbors):
                for src, dst, edge_inter in _get_edges_between(G, cls_id, target_id, "INTERAGIT_AVEC", symmetric=True):
                    niveau = edge_inter.get("niveau", "")
                    results.append({
                        "rule": "2HOP_BRAND_CLASS_INTERACTION",
                        "path": [
                            _format_step(brand_id, "CONTIENT", dci_id, edge_contient),
                            _format_step(dci_id, "MEMBRE_DE", cls_id, edge_cls),
                            _format_step(src, "INTERAGIT_AVEC", dst, edge_inter),
                        ],
                        "conclusion": (
                            f"{brand_id} ({dci_id}, membre de {cls_id}) interagit avec {target_id} "
                            f"(niveau ANSM : {niveau})."
                        ),
                    })

    results.sort(key=lambda r: LEVEL_RANK.get(
        next((s["niveau"] for s in r["path"] if "niveau" in s), ""), 99
    ))
    return results

def traverse_2hop_duplicate_dci(G: nx.MultiDiGraph, brand_a: str, brand_b: str) -> list[dict]:
    """2 sauts : BRAND_A -> CONTIENT -> DRUG <- CONTIENT <- BRAND_B (doublon de substance active)."""
    if brand_a == brand_b or not (G.has_node(brand_a) and G.has_node(brand_b)):
        return []
    dcis_a = dict(_dcis_of_brand(G, brand_a))
    dcis_b = dict(_dcis_of_brand(G, brand_b))
    common = sorted(set(dcis_a.keys()) & set(dcis_b.keys()))

    results = []
    for dci_id in common:
        results.append({
            "rule": "2HOP_DOUBLON_DCI",
            "path": [
                _format_step(brand_a, "CONTIENT", dci_id, dcis_a[dci_id]),
                _format_step(brand_b, "CONTIENT", dci_id, dcis_b[dci_id]),
            ],
            "conclusion": (
                f"Doublon de principe actif : {brand_a} et {brand_b} contiennent tous deux {dci_id}."
            ),
        })
    return results


def _classes_of_dci(G: nx.MultiDiGraph, dci_id: str) -> list[tuple[str, dict]]:
    """Retourne [(cls_id, edge_data), ...] pour une substance (DRUG_*)."""
    if not G.has_node(dci_id):
        return []
    classes = []
    for _, target, d in G.out_edges(dci_id, data=True):
        if d.get("predicate") == "MEMBRE_DE":
            classes.append((target, d))
    return classes


def traverse_3hop_brand_to_brand(G: nx.MultiDiGraph, brand_a: str, brand_b: str) -> list[dict]:
    """3 sauts :
    1) BRAND_A -> CONTIENT -> DRUG_A -> INTERAGIT_AVEC -> DRUG_B <- CONTIENT <- BRAND_B
    2) Extension classe : BRAND_A -> DRUG_A -> INTERAGIT_AVEC -> CLS_B <- MEMBRE_DE <- DRUG_B <- BRAND_B
    """
    if not (G.has_node(brand_a) and G.has_node(brand_b)):
        return []
    dcis_a = _dcis_of_brand(G, brand_a)
    dcis_b = _dcis_of_brand(G, brand_b)

    results = []
    for dci_a, edge_a in dcis_a:
        for dci_b, edge_b in dcis_b:
            if dci_a == dci_b:
                continue
            # 1) Interaction directe DCI_A <-> DCI_B
            for src, dst, edge_inter in _get_edges_between(G, dci_a, dci_b, "INTERAGIT_AVEC", symmetric=True):
                niveau = edge_inter.get("niveau", "")
                results.append({
                    "rule": "3HOP_BRAND_INTERACTION",
                    "path": [
                        _format_step(brand_a, "CONTIENT", dci_a, edge_a),
                        _format_step(src, "INTERAGIT_AVEC", dst, edge_inter),
                        _format_step(brand_b, "CONTIENT", dci_b, edge_b),
                    ],
                    "conclusion": (
                        f"Interaction detectee entre {brand_a} ({dci_a}) et {brand_b} ({dci_b}) "
                        f"- niveau ANSM : {niveau}."
                    ),
                })

            # 2) Interaction via classe : DCI_A <-> CLS_B (ou DCI_B <-> CLS_A)
            for cls_b, edge_cls_b in _classes_of_dci(G, dci_b):
                for src, dst, edge_inter in _get_edges_between(G, dci_a, cls_b, "INTERAGIT_AVEC", symmetric=True):
                    niveau = edge_inter.get("niveau", "")
                    results.append({
                        "rule": "3HOP_BRAND_CLASS_INTERACTION",
                        "path": [
                            _format_step(brand_a, "CONTIENT", dci_a, edge_a),
                            _format_step(src, "INTERAGIT_AVEC", dst, edge_inter),
                            _format_step(dci_b, "MEMBRE_DE", cls_b, edge_cls_b),
                            _format_step(brand_b, "CONTIENT", dci_b, edge_b),
                        ],
                        "conclusion": (
                            f"Interaction via classe ({cls_b}) entre {brand_a} ({dci_a}) et {brand_b} ({dci_b}) "
                            f"- niveau ANSM : {niveau}."
                        ),
                    })

            for cls_a, edge_cls_a in _classes_of_dci(G, dci_a):
                for src, dst, edge_inter in _get_edges_between(G, dci_b, cls_a, "INTERAGIT_AVEC", symmetric=True):
                    niveau = edge_inter.get("niveau", "")
                    results.append({
                        "rule": "3HOP_BRAND_CLASS_INTERACTION",
                        "path": [
                            _format_step(brand_a, "CONTIENT", dci_a, edge_a),
                            _format_step(dci_a, "MEMBRE_DE", cls_a, edge_cls_a),
                            _format_step(src, "INTERAGIT_AVEC", dst, edge_inter),
                            _format_step(brand_b, "CONTIENT", dci_b, edge_b),
                        ],
                        "conclusion": (
                            f"Interaction via classe ({cls_a}) entre {brand_a} ({dci_a}) et {brand_b} ({dci_b}) "
                            f"- niveau ANSM : {niveau}."
                        ),
                    })

    results.sort(key=lambda r: LEVEL_RANK.get(
        next((s["niveau"] for s in r["path"] if "niveau" in s), ""), 99
    ))
    return results


def query_multi_hop(G: nx.MultiDiGraph, entity_a: str, entity_b: str | None = None) -> dict:
    """Point d'entree unifie pour les traversees multi-etapes (2 et 3 sauts)."""
    findings = []
    if entity_b:
        findings.extend(traverse_2hop_duplicate_dci(G, entity_a, entity_b))
        findings.extend(traverse_3hop_brand_to_brand(G, entity_a, entity_b))
    else:
        findings.extend(traverse_2hop_brand_interactions(G, entity_a))

    return {
        "query": {"entity_a": entity_a, "entity_b": entity_b},
        "count": len(findings),
        "results": findings,
        "disclaimer": "L'absence de relation dans le graphe ne signifie jamais l'absence de risque.",
    }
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
    }


def export_graph(G: nx.MultiDiGraph, out_dir) -> dict[str, Path]:
    """Ecrit graph.json (rechargeable), graph.graphml (Gephi), nodes.csv, edges.csv, triples.jsonl, stats.json."""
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
        w.writerow(["subject", "predicate", "object", "niveau", "population",
                    "n_evidence", "best_tier", "sources"])
        for u, v, d in G.edges(data=True):
            w.writerow([u, d["predicate"], v, d["niveau"], d["population"],
                        d["n_evidence"], d["best_tier"], ";".join(d["sources"])])

    # triples.jsonl : graphe re-ecrit au format commun (une ligne par preuve), pour audit
    paths["triples"] = out / "triples.jsonl"
    with open(paths["triples"], "w", encoding="utf-8") as f:
        for u, v, d in G.edges(data=True):
            for e in d["evidence"]:
                row = {"subject": u, "predicate": d["predicate"], "object": v,
                       "chunk_id": e["chunk_id"], "source": e["source"], "tier": e["tier"],
                       "version_date": e["version_date"], "citation": e["citation"],
                       "niveau": d["niveau"]}
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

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
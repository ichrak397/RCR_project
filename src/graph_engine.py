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
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import networkx as nx

try:
    from src.ids import SYMMETRIC, triple_id
    from src.ansm_review_policy import (
        REVIEW_STATUSES,
        applicability_scope_conflict,
        build_export_manifest,
        canonical_applicability_digest,
        canonical_row_digest,
        effective_review_status,
        evaluate_applicability_for_context,
        is_ansm_interaction_evidence_blocked,
        is_from_gated_interactions_file,
        is_trusted_direct_source_path,
        validate_applicability_shape,
        verify_export_manifest_bytes,
    )
except ImportError:  # execution directe : python src/graph_engine.py
    from ids import SYMMETRIC, triple_id
    from ansm_review_policy import (
        REVIEW_STATUSES,
        applicability_scope_conflict,
        build_export_manifest,
        canonical_applicability_digest,
        canonical_row_digest,
        effective_review_status,
        evaluate_applicability_for_context,
        is_ansm_interaction_evidence_blocked,
        is_from_gated_interactions_file,
        is_trusted_direct_source_path,
        validate_applicability_shape,
        verify_export_manifest_bytes,
    )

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

EVIDENCE_FIELDS = [
    "triple_id", "chunk_id", "source", "tier", "version_date",
    "citation", "extractor", "model",
    "review_status", "approval_ref", "applicability", "scope_note_fr",
    "legacy_review", "source_file", "loaded_from", "origin_file",
    "provenance_verified", "provenance_status",
]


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

    # Phase A optional metadata & applicability validation
    if "review_status" in t and t.get("review_status") is not None:
        rs = t.get("review_status")
        if not isinstance(rs, str) or not rs.strip():
            errors.append("review_status must be a non-empty string if present")
        elif rs.strip() not in REVIEW_STATUSES:
            errors.append(f"review_status invalid: {rs}")
        else:
            if rs.strip() == "approved_active":
                ar = t.get("approval_ref")
                if not isinstance(ar, str) or not ar.strip():
                    errors.append("approval_ref required (non-empty string) if review_status=approved_active")
                app = t.get("applicability")
                if not isinstance(app, dict):
                    errors.append("applicability required (object) if review_status=approved_active")

    if "applicability" in t and t.get("applicability") is not None:
        for ae in validate_applicability_shape(t.get("applicability")):
            errors.append(f"applicability: {ae}")

    for str_field in ("scope_note_fr", "legacy_review", "source_file"):
        if str_field in t and t.get(str_field) is not None and not isinstance(t.get(str_field), str):
            errors.append(f"{str_field} must be a string if present")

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
    """chunks.jsonl -> {chunk_id: {text, source_name, tier, version_date, collected, file}}"""
    keep = ("text", "source_name", "tier", "version_date", "collected", "file")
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


def load_triples(
    paths,
    chunks: dict | None = None,
    *,
    trusted_source_paths=None,
    trusted_manifest_digest: str | None = None,
    hmac_key: str | bytes | None = None,
):
    """Lit un ou plusieurs fichiers JSONL au format commun (8 champs + niveau).

    Provenance rules:
    - loaded_from is always stamped from the opened file path (never trusted from input).
    - origin_file is verified ONLY when the full resolved path is in the exact trusted
      direct-source allowlist, OR when an out-of-band trusted_manifest_digest / hmac_key
      verifies the manifest + file SHA-256 + per-row canonical digests.
    - A sibling export_manifest.json without out-of-band proof is never trusted.
    """
    if isinstance(paths, (str, Path)):
        paths = [paths]
    valid, rejected = [], []
    effective_hmac = hmac_key if hmac_key is not None else os.getenv("PHARMEAZOR_MANIFEST_KEY")

    for p in paths:
        p = Path(p)
        is_trusted = is_trusted_direct_source_path(p, trusted_source_paths=trusted_source_paths)

        raw_bytes = p.read_bytes()
        raw_text = raw_bytes.decode("utf-8")
        lines = raw_text.splitlines()
        non_empty_count = sum(1 for ln in lines if ln.strip())

        manifest_ok = False
        manifest_row_digests: list[str] = []
        if not is_trusted and (trusted_manifest_digest is not None or effective_hmac is not None):
            m_path = p.with_name("export_manifest.json")
            if m_path.exists():
                m_ok, m_obj, _ = verify_export_manifest_bytes(
                    m_path.read_bytes(),
                    trusted_manifest_digest=trusted_manifest_digest,
                    hmac_key=effective_hmac,
                )
                if m_ok and m_obj is not None:
                    file_sha = hashlib.sha256(raw_bytes).hexdigest()
                    if (
                        file_sha == m_obj.get("triples_sha256")
                        and non_empty_count == m_obj.get("row_count")
                        and isinstance(m_obj.get("row_digests"), list)
                        and len(m_obj["row_digests"]) == non_empty_count
                    ):
                        manifest_ok = True
                        manifest_row_digests = m_obj["row_digests"]

        row_idx = 0
        for n, line in enumerate(lines, 1):
            if not line.strip():
                continue
            try:
                raw = json.loads(line)
                if not isinstance(raw, dict):
                    raise ValueError("la ligne n'est pas un objet JSON")
            except ValueError as e:
                rejected.append({"file": p.name, "line": n,
                                 "errors": [f"JSON invalide : {e}"], "raw": line.strip()[:300]})
                row_idx += 1
                continue
            t = canonicalize(raw)
            errs = validate_triple(t, chunks)
            if errs:
                rejected.append({"file": p.name, "line": n, "errors": errs, "raw": raw})
                row_idx += 1
                continue
            t["tier"] = int(t["tier"])
            t["niveau"] = (t.get("niveau") or "").strip()
            t["population"] = (t.get("population") or "").strip()
            # identifiant de preuve calcule (jamais saisi a la main)
            t["triple_id"] = triple_id(t["subject"], t["predicate"], t["object"],
                                       t["chunk_id"], t["citation"])
            t["_file"] = p.name
            t["loaded_from"] = p.name

            sf = t.get("source_file")
            if isinstance(sf, str) and sf.strip():
                t["source_file"] = sf.strip()
            elif chunks is not None and t["chunk_id"] in chunks and chunks[t["chunk_id"]].get("file"):
                t["source_file"] = str(chunks[t["chunk_id"]]["file"]).strip()
            else:
                t["source_file"] = ""

            if is_trusted:
                t["origin_file"] = p.name
                t["provenance_verified"] = True
                t["provenance_status"] = "verified_direct"
            elif manifest_ok and row_idx < len(manifest_row_digests) and canonical_row_digest(raw) == manifest_row_digests[row_idx]:
                raw_origin = str(raw.get("origin_file") or "").strip()
                if raw_origin and raw_origin != "unverified":
                    t["origin_file"] = raw_origin
                    t["provenance_verified"] = True
                    t["provenance_status"] = "verified_manifest"
                else:
                    t["origin_file"] = "unverified"
                    t["provenance_verified"] = False
                    t["provenance_status"] = "unverified"
            else:
                t["origin_file"] = "unverified"
                t["provenance_verified"] = False
                t["provenance_status"] = "unverified"

            row_idx += 1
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
    """Un fait canonique (base). Phase A: review/applicability not in key to preserve evidence;
    deduplication must be conservative for conflicting applicability (handled separately).
    """
    return (t["subject"], t["predicate"], t["object"],
            (t.get("niveau") or "").strip(), (t.get("population") or "").strip())


def dedupe_triples(triples: list[dict]):
    """Fusionne les triplets qui expriment le meme fait.

    - doublon exact (meme preuve, provenance, review_status et applicabilite) -> supprime
    - meme fait, preuves ou applicabilites differentes -> UN fait, preuves cumulees (conflits preserves)
    - miroir A->B / B->A -> deja ramene au meme sens par canonicalize()
    Retourne (faits, rapport).
    """
    facts: dict[tuple, dict] = {}
    seen_ids = set()
    exact_dupes = 0

    str_fields = (
        "extractor", "model", "review_status", "approval_ref",
        "scope_note_fr", "legacy_review", "source_file",
        "loaded_from", "origin_file", "provenance_status",
    )

    for t in triples:
        k = fact_key(t)
        ev = {f: t.get(f, "") for f in EVIDENCE_FIELDS}
        for sf in str_fields:
            v = ev.get(sf)
            ev[sf] = str(v).strip() if v is not None else ""
        ev["provenance_verified"] = bool(t.get("provenance_verified") is True)
        if not ev["provenance_status"]:
            ev["provenance_status"] = "verified_direct" if ev["provenance_verified"] else "unverified"

        app_dig = canonical_applicability_digest(ev.get("applicability"))
        prov_sig = (
            ev["origin_file"],
            ev["loaded_from"],
            ev["provenance_verified"],
            effective_review_status(ev),
            ev["approval_ref"],
            app_dig,
        )
        duplicate_key = (t["triple_id"], k, prov_sig)

        if duplicate_key in seen_ids:
            exact_dupes += 1
            continue

        seen_ids.add(duplicate_key)
        if k not in facts:
            facts[k] = {"subject": k[0], "predicate": k[1], "object": k[2],
                        "niveau": k[3], "population": k[4], "evidence": [ev]}
        else:
            facts[k]["evidence"].append(ev)

    # meme chunk + meme citation sous deux triple_id (ex. extracteurs differents) -> une preuve
    # MAIS on preserve les conflits de provenance / review_status / applicabilite !
    same_evidence = 0
    for fact in facts.values():
        uniq, seen = [], set()
        for ev in fact["evidence"]:
            app_dig = canonical_applicability_digest(ev.get("applicability"))
            prov_sig = (
                ev.get("origin_file", ""),
                ev.get("loaded_from", ""),
                bool(ev.get("provenance_verified") is True),
                effective_review_status(ev),
                ev.get("approval_ref", ""),
                app_dig,
            )
            sig = (ev.get("chunk_id", ""), norm_text(ev.get("citation", "")), prov_sig)
            if sig in seen:
                same_evidence += 1
                continue
            seen.add(sig)
            uniq.append(ev)
        fact["evidence"] = sorted(uniq, key=lambda e: (e.get("tier", 99), e.get("source", ""), e.get("chunk_id", "")))

    # Gated-only scope conflict detection (strictly scoped to gated ANSM evidence)
    gated_conflicts = 0
    for fact in facts.values():
        if fact.get("predicate") != "INTERAGIT_AVEC":
            continue
        conflict, reason = applicability_scope_conflict(fact.get("evidence", []))
        if conflict:
            fact["_gated_ansm_applicability_conflict"] = True
            fact["_gated_ansm_conflict_reason"] = reason
            gated_conflicts += 1

    report = {
        "triplets_en_entree": len(triples),
        "doublons_exacts": exact_dupes,
        "preuves_identiques_fusionnees": same_evidence,
        "faits_uniques": len(facts),
        "gated_scope_conflicts": gated_conflicts,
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
            gated_ansm_applicability_conflict=bool(f.get("_gated_ansm_applicability_conflict")),
            gated_ansm_conflict_reason=f.get("_gated_ansm_conflict_reason", ""),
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
    G.graph["gated_scope_conflicts"] = sum(
        1 for _, _, d in G.edges(data=True) if d.get("gated_ansm_applicability_conflict")
    )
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
def _labels_for_traversal_nodes(G: nx.MultiDiGraph, *node_ids: str) -> list[str]:
    """Collect substance and brand labels cleanly from graph nodes for applicability checks."""
    labels: list[str] = []
    seen: set[str] = set()
    for nid in node_ids:
        if not nid or not (nid.startswith("DRUG_") or nid.startswith("BRAND_")):
            continue
        node_attrs = G.nodes[nid] if nid in G else {}
        candidates = [
            node_attrs.get("label"),
            node_attrs.get("dci_fr"),
            default_label(nid),
        ]
        for cand in candidates:
            if isinstance(cand, str) and cand.strip():
                val = cand.strip()
                if val not in seen:
                    seen.add(val)
                    labels.append(val)
    return labels


def _filter_edge_for_traversal(
    edge_data: dict,
    predicate: str,
    *,
    resolved_labels: list[str] | None = None,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> dict | None:
    """Enforce Phase A Option A gating and applicability on multi-hop INTERAGIT_AVEC edges."""
    if predicate != "INTERAGIT_AVEC":
        return edge_data

    ev_list = edge_data.get("evidence") or []
    if not ev_list:
        return None

    conflict_flag = bool(edge_data.get("gated_ansm_applicability_conflict"))
    conflict_calc, _ = applicability_scope_conflict(ev_list)
    gated_conflict = conflict_flag or conflict_calc

    kept_ev: list[dict] = []
    for ev in ev_list:
        blocked, _ = is_ansm_interaction_evidence_blocked(
            ev, predicate="INTERAGIT_AVEC", gated_conflict=gated_conflict
        )
        if blocked:
            continue
        is_ansm_or_gated = is_from_gated_interactions_file(ev) or (
            str(ev.get("source") or "").strip().upper() == "ANSM"
        )
        if is_ansm_or_gated:
            eval_res = evaluate_applicability_for_context(
                ev,
                resolved_medicine_labels=resolved_labels,
                medicine_identity_confident=bool(resolved_labels),
                dose_mg_per_day=dose_mg_per_day,
                dose_known=(dose_mg_per_day is not None),
                clinical_context_codes=clinical_context_codes,
                clinical_context_known=(clinical_context_codes is not None),
            )
            if not eval_res.allowed or eval_res.review_required:
                continue
        kept_ev.append(ev)

    if not kept_ev:
        return None
    return {**edge_data, "evidence": kept_ev}


def _get_edges_between(
    G: nx.MultiDiGraph,
    u: str,
    v: str,
    predicate: str,
    symmetric: bool = False,
    *,
    resolved_labels: list[str] | None = None,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> list[tuple[str, str, dict]]:
    """Recupere toutes les aretes actives d'un predicat donne entre u et v (et v->u si symetrique)."""
    found = []
    if G.has_edge(u, v):
        for d in G[u][v].values():
            if d.get("predicate") == predicate:
                fd = _filter_edge_for_traversal(
                    d,
                    predicate,
                    resolved_labels=resolved_labels,
                    dose_mg_per_day=dose_mg_per_day,
                    clinical_context_codes=clinical_context_codes,
                )
                if fd is not None:
                    found.append((u, v, fd))
    if symmetric and u != v and G.has_edge(v, u):
        for d in G[v][u].values():
            if d.get("predicate") == predicate:
                fd = _filter_edge_for_traversal(
                    d,
                    predicate,
                    resolved_labels=resolved_labels,
                    dose_mg_per_day=dose_mg_per_day,
                    clinical_context_codes=clinical_context_codes,
                )
                if fd is not None:
                    found.append((v, u, fd))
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


def traverse_2hop_brand_interactions(
    G: nx.MultiDiGraph,
    brand_id: str,
    *,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> list[dict]:
    """2 sauts :
    - Direct : BRAND -> CONTIENT -> DRUG -> INTERAGIT_AVEC -> TARGET
    - Via classe : BRAND -> CONTIENT -> DRUG -> MEMBRE_DE -> CLS -> INTERAGIT_AVEC -> TARGET
    """
    results = []
    for dci_id, edge_contient in _dcis_of_brand(G, brand_id):
        # 1) Interactions directes de la substance
        neighbors = set(G.successors(dci_id)) | set(G.predecessors(dci_id))
        for target_id in sorted(neighbors):
            labels = _labels_for_traversal_nodes(G, brand_id, dci_id, target_id)
            for src, dst, edge_inter in _get_edges_between(
                G, dci_id, target_id, "INTERAGIT_AVEC", symmetric=True,
                resolved_labels=labels,
                dose_mg_per_day=dose_mg_per_day,
                clinical_context_codes=clinical_context_codes,
            ):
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
                labels = _labels_for_traversal_nodes(G, brand_id, dci_id, target_id)
                for src, dst, edge_inter in _get_edges_between(
                    G, cls_id, target_id, "INTERAGIT_AVEC", symmetric=True,
                    resolved_labels=labels,
                    dose_mg_per_day=dose_mg_per_day,
                    clinical_context_codes=clinical_context_codes,
                ):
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


def traverse_3hop_brand_to_brand(
    G: nx.MultiDiGraph,
    brand_a: str,
    brand_b: str,
    *,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> list[dict]:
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
            labels = _labels_for_traversal_nodes(G, brand_a, dci_a, brand_b, dci_b)
            # 1) Interaction directe DCI_A <-> DCI_B
            for src, dst, edge_inter in _get_edges_between(
                G, dci_a, dci_b, "INTERAGIT_AVEC", symmetric=True,
                resolved_labels=labels,
                dose_mg_per_day=dose_mg_per_day,
                clinical_context_codes=clinical_context_codes,
            ):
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
                for src, dst, edge_inter in _get_edges_between(
                    G, dci_a, cls_b, "INTERAGIT_AVEC", symmetric=True,
                    resolved_labels=labels,
                    dose_mg_per_day=dose_mg_per_day,
                    clinical_context_codes=clinical_context_codes,
                ):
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
                for src, dst, edge_inter in _get_edges_between(
                    G, dci_b, cls_a, "INTERAGIT_AVEC", symmetric=True,
                    resolved_labels=labels,
                    dose_mg_per_day=dose_mg_per_day,
                    clinical_context_codes=clinical_context_codes,
                ):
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

            # 3) Interaction classe-a-classe : DCI_A -> CLS_A <-> CLS_B <- DCI_B
            for cls_a, edge_cls_a in _classes_of_dci(G, dci_a):
                for cls_b, edge_cls_b in _classes_of_dci(G, dci_b):
                    if cls_a == cls_b:
                        continue
                    for src, dst, edge_inter in _get_edges_between(
                        G, cls_a, cls_b, "INTERAGIT_AVEC", symmetric=True,
                        resolved_labels=labels,
                        dose_mg_per_day=dose_mg_per_day,
                        clinical_context_codes=clinical_context_codes,
                    ):
                        niveau = edge_inter.get("niveau", "")
                        results.append({
                            "rule": "3HOP_BRAND_CLASS_INTERACTION",
                            "path": [
                                _format_step(brand_a, "CONTIENT", dci_a, edge_a),
                                _format_step(dci_a, "MEMBRE_DE", cls_a, edge_cls_a),
                                _format_step(src, "INTERAGIT_AVEC", dst, edge_inter),
                                _format_step(dci_b, "MEMBRE_DE", cls_b, edge_cls_b),
                                _format_step(brand_b, "CONTIENT", dci_b, edge_b),
                            ],
                            "conclusion": (
                                f"Interaction via classes ({cls_a} <-> {cls_b}) entre "
                                f"{brand_a} ({dci_a}) et {brand_b} ({dci_b}) - niveau ANSM : {niveau}."
                            ),
                        })

    results.sort(key=lambda r: LEVEL_RANK.get(
        next((s["niveau"] for s in r["path"] if "niveau" in s), ""), 99
    ))
    return results


def query_multi_hop(
    G: nx.MultiDiGraph,
    entity_a: str,
    entity_b: str | None = None,
    *,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> dict:
    """Point d'entree unifie pour les traversees multi-etapes (2 et 3 sauts)."""
    findings = []
    if entity_b:
        findings.extend(traverse_2hop_duplicate_dci(G, entity_a, entity_b))
        findings.extend(
            traverse_3hop_brand_to_brand(
                G, entity_a, entity_b,
                dose_mg_per_day=dose_mg_per_day,
                clinical_context_codes=clinical_context_codes,
            )
        )
    else:
        findings.extend(
            traverse_2hop_brand_interactions(
                G, entity_a,
                dose_mg_per_day=dose_mg_per_day,
                clinical_context_codes=clinical_context_codes,
            )
        )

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
    ansm_inter_ev = [
        e
        for _, _, d in edges
        if d.get("predicate") == "INTERAGIT_AVEC"
        for e in d.get("evidence", [])
        if str(e.get("source", "")).strip().upper() == "ANSM" or is_from_gated_interactions_file(e)
    ]
    review_counts = dict(Counter(effective_review_status(e) for e in ansm_inter_ev))
    prov_counts = dict(Counter("verified" if e.get("provenance_verified") is True else "unverified" for e in ansm_inter_ev))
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
        "gated_scope_conflicts": G.graph.get("gated_scope_conflicts", 0),
        "ansm_review_summary": {
            "total_ansm_interaction_evidence": len(ansm_inter_ev),
            "by_effective_review_status": review_counts,
            "by_provenance_verified": prov_counts,
        },
    }


def export_graph(G: nx.MultiDiGraph, out_dir, *, hmac_key: str | bytes | None = None) -> dict[str, Path]:
    """Ecrit graph.json (rechargeable), graph.graphml (Gephi), nodes.csv, edges.csv, triples.jsonl, stats.json, export_manifest.json."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {}

    # JSON node-link : format complet, preuves comprises
    data = nx.node_link_data(G, edges="edges")
    paths["json"] = out / "graph.json"
    graph_json_bytes = json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")
    paths["json"].write_bytes(graph_json_bytes)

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
    row_digests: list[str] = []
    triples_lines: list[str] = []
    optional_keys = (
        "population", "extractor", "model",
        "review_status", "approval_ref", "applicability", "scope_note_fr",
        "legacy_review", "source_file", "loaded_from", "origin_file",
        "provenance_verified", "provenance_status",
    )
    for u, v, d in G.edges(data=True):
        for e in d["evidence"]:
            row = {
                "subject": u,
                "predicate": d["predicate"],
                "object": v,
                "chunk_id": e.get("chunk_id", ""),
                "source": e.get("source", ""),
                "tier": e.get("tier", ""),
                "version_date": e.get("version_date", ""),
                "citation": e.get("citation", ""),
                "niveau": d.get("niveau", ""),
            }
            if d.get("population"):
                row["population"] = d.get("population")
            for kf in optional_keys:
                val = e.get(kf)
                if kf == "provenance_verified":
                    if kf in e and val is not None:
                        row[kf] = bool(val)
                elif val not in ("", None):
                    row[kf] = val
            row_digests.append(canonical_row_digest(row))
            triples_lines.append(json.dumps(row, ensure_ascii=False) + "\n")

    triples_bytes = "".join(triples_lines).encode("utf-8")
    paths["triples"].write_bytes(triples_bytes)

    effective_hmac = hmac_key if hmac_key is not None else os.getenv("PHARMEAZOR_MANIFEST_KEY")
    manifest = build_export_manifest(triples_bytes, graph_json_bytes, row_digests, hmac_key=effective_hmac)
    paths["manifest"] = out / "export_manifest.json"
    paths["manifest"].write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    paths["stats"] = out / "stats.json"
    stats = graph_stats(G)
    stats["interaction_conflicts"] = G.graph.get("interaction_conflicts", [])
    paths["stats"].write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return paths


def load_graph(
    json_path,
    *,
    trusted_manifest_digest: str | None = None,
    hmac_key: str | bytes | None = None,
) -> nx.MultiDiGraph:
    """Recharge un graphe exporte par export_graph() (graph.json).
    Marks evidence unverified unless verified via out-of-band trusted_manifest_digest or hmac_key.
    """
    jp = Path(json_path)
    graph_bytes = jp.read_bytes()
    data = json.loads(graph_bytes.decode("utf-8"))
    G = nx.node_link_graph(data, directed=True, multigraph=True, edges="edges")

    effective_hmac = hmac_key if hmac_key is not None else os.getenv("PHARMEAZOR_MANIFEST_KEY")
    manifest_ok = False
    if trusted_manifest_digest is not None or effective_hmac is not None:
        m_path = jp.with_name("export_manifest.json")
        if m_path.exists():
            m_ok, m_obj, _ = verify_export_manifest_bytes(
                m_path.read_bytes(),
                trusted_manifest_digest=trusted_manifest_digest,
                hmac_key=effective_hmac,
            )
            if m_ok and m_obj is not None:
                if hashlib.sha256(graph_bytes).hexdigest() == m_obj.get("graph_json_sha256"):
                    manifest_ok = True

    if not manifest_ok:
        for _, _, d in G.edges(data=True):
            for ev in d.get("evidence", []):
                ev["provenance_verified"] = False
                ev["provenance_status"] = "unverified"
                ev["origin_file"] = "unverified"
                ev["loaded_from"] = jp.name
    return G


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
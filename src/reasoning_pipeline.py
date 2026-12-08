"""
reasoning_pipeline.py
Neuro-symbolic clinical reasoning pipeline for Pharmeazor (Semaine 4 - P5).
Combines:
  1. Entity & ambiguity resolution (src/drug_resolver.py + src/ids.py)
  2. Multi-hop graph traversals (src/graph_engine.py + adapter)
  3. 4 symbolic rule families (src/rules_engine.py if merged, else contractual adapter):
       - regle_heritage_classe (Classe -> Substance)
       - regle_doublon_dci (2 brands sharing the same DCI)
       - regle_classe_grossesse (Pregnancy contraindications by drug/class)
       - regle_substitution_equivalent (EQUIVALENT_DE / same DCI+dosage+form)
  4. Hybrid RAG context enrichment (src/hybrid_search_v2.py)
  5. Guided LLM synthesis (openai/gpt-oss-120b via Groq) with disk cache
     and deterministic fallback mode (use_llm=False).

Keeps src/rag_pipeline.py 100% intact and backward-compatible.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

import networkx as nx

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.drug_resolver import (
    _load_mappings,
    detect_section_targets,
    detect_source_filter,
    norm_arabic,
    norm_drug_key,
    norm_latin,
    resolve_name,
)
from src.graph_engine import (
    LEVEL_RANK,
    build_graph,
    dedupe_triples,
    load_chunks,
    load_entities,
    load_triples,
)
from src.hybrid_search_v2 import search as hybrid_search
from src.ids import brand_id, resolve_drug_id, triple_id
try:
    from src.ansm_review_policy import (
        TRUSTED_DIRECT_SOURCE_PATHS,
        applicability_scope_conflict,
        evaluate_applicability_for_context,
        evidence_active_approved_for_gated,
        filter_safe_rag_chunks,
        is_ansm_interaction_evidence_blocked,
        is_blocked_for_active_reasoning,
        is_from_gated_interactions_file,
        is_gated_loaded_from,
        policy_fingerprint,
    )
except ImportError:
    from ansm_review_policy import (
        TRUSTED_DIRECT_SOURCE_PATHS,
        applicability_scope_conflict,
        evaluate_applicability_for_context,
        evidence_active_approved_for_gated,
        filter_safe_rag_chunks,
        is_ansm_interaction_evidence_blocked,
        is_blocked_for_active_reasoning,
        is_from_gated_interactions_file,
        is_gated_loaded_from,
        policy_fingerprint,
    )

MODEL_NAME = "openai/gpt-oss-120b"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
ANSM_ENTRIES_PATH = ROOT / "data" / "records" / "ansm_entries.jsonl"
ENTITIES_PATH = ROOT / "data" / "entities.csv"
GRAPH_DIR = ROOT / "data" / "graph"
CACHE_PATH = ROOT / "data" / "llm_reasoning_cache.json"

SAFETY_NOTICE = (
    "L'absence d'une relation dans le graphe de connaissances Pharmeazor "
    "ne signifie jamais une absence de risque clinique."
)

NO_CLINICAL_RCP_DRUGS = {"DRUG_12_nefopam"}

CLASS_OR_META_TERMS = {
    "ains", "anti inflammatoire", "anti inflammatoires", "antibiotique", "antibiotiques",
    "antihypertenseur", "antihypertenseurs", "beta bloquant", "beta bloquants",
    "diuretique", "diuretiques", "iec", "ara2", "macrolide", "macrolides",
    "fluoroquinolone", "fluoroquinolones", "aminoside", "aminosides",
    "ansm", "thesaurus", "anti-inflammatory", "antibiotic", "antihypertensive",
}

PREGNANCY_KEYWORDS = {
    "grossesse", "enceinte", "pregnancy", "pregnant", "trimester", "trimestre",
    "gestation", "gestational", "foetal", "fetal", "حمل", "الحمل", "حامل",
}

INTERACTION_KEYWORDS = {
    "interaction", "interactions", "associer", "association", "ensemble",
    "concomitant", "concomitante", "combiner", "combine", "simultane",
    "simultanement", "cumul", "doublon", "meme temps", "with", "combine",
    "تفاعلات", "تداخلات", "مع", "الجمع",
}

SUBSTITUTION_KEYWORDS = {
    "equivalent", "equivalents", "generique", "generiques", "rupture",
    "substitution", "substituer", "remplacer", "remplacement", "alternative",
    "بديل", "بدائل", "مثائل",
}

REASONING_SYSTEM_PROMPT = """Tu es Pharmeazor, un assistant de raisonnement clinique neuro-symbolique rigoureux.
Tu reçois :
1. Les RÈGLES SYMBOLIQUES et TRAVERSÉES DE GRAPHE déjà déduites de manière déterministe (champs `rule`, `path`, `conclusion`, `niveau_ansm`, `evidence`).
2. Des EXTRAITS DOCUMENTAIRES (RAG) pour compléter les preuves citables.

Règles impératives :
- Ne contredis JAMAIS les conclusions et niveaux ANSM des faits symboliques fournis.
- Conserve EXACTEMENT tout niveau ANSM (`contre_indication`, `association_deconseillee`, `precaution_emploi`, `a_prendre_en_compte`) présent dans `niveau_ansm`.
- N'invente JAMAIS de fait, de dose, d'interaction ou de citation absent des preuves fournies.
- Cite systématiquement chaque preuve utilisée avec son `chunk_id` et sa `source` (format : `[source | chunk_id]`).
- Réponds dans la langue de la question (français, anglais ou arabe).
- Rappelle explicitement qu'une absence d'interaction détectée ne signifie pas absence de risque si aucune interaction n'est trouvée.
"""

_cached_graph: nx.MultiDiGraph | None = None
_cached_graph_sig: tuple | None = None
_cached_rules_module = None
_rules_checked = False


def _get_external_rules_module():
    """Detect optional P3 src/rules_engine.py if merged on the active branch."""
    global _cached_rules_module, _rules_checked
    if not _rules_checked:
        _rules_checked = True
        try:
            _cached_rules_module = importlib.import_module("src.rules_engine")
        except ImportError:
            _cached_rules_module = None
    return _cached_rules_module


def _load_dotenv() -> None:
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def _hydrate_miph_nomenclature_triples(chunks_path: Path = CHUNKS_PATH) -> list[dict]:
    """
    Fallback adapter when data/graph/triples_nomenclature.jsonl is not yet merged:
    builds verified CONTIENT & EQUIVALENT_DE triples directly from MIPH Nomenclature chunks
    for the 40 catalogued DCIs, preserving exact chunk_id and verbatim citations.
    """
    triples: list[dict] = []
    if not chunks_path.exists():
        return triples

    by_equivalence_group: dict[tuple[str, str, str], list[tuple[str, dict]]] = defaultdict(list)

    with chunks_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            c = json.loads(line)
            if str(c.get("section", "")).strip().lower() != "nomenclature aout 2026":
                continue
            raw_drug = str(c.get("drug", ""))
            # Skip uncatalogued multi-ingredient combinations with '/'
            drug_id = resolve_drug_id(raw_drug)
            if not drug_id:
                continue

            text = c.get("text", "")
            m_brand = re.search(r"NOM DE MARQUE\s*:\s*(.+)", text, flags=re.I)
            m_forme = re.search(r"FORME\s*:\s*(.+)", text, flags=re.I)
            m_dosage = re.search(r"DOSAGE\s*:\s*(.+)", text, flags=re.I)
            m_enreg = re.search(r"N°ENREGISTREMENT\s*:\s*(.+)", text, flags=re.I)
            if not (m_brand and m_enreg):
                continue

            brand_name = m_brand.group(1).strip()
            forme = m_forme.group(1).strip() if m_forme else ""
            dosage = m_dosage.group(1).strip() if m_dosage else ""
            enreg = m_enreg.group(1).strip()
            b_id = brand_id(brand_name, dosage, forme, enreg)
            vdate = str(c.get("version_date") or c.get("collected") or "")
            cit = m_brand.group(0).strip()

            triples.append({
                "subject": b_id,
                "predicate": "CONTIENT",
                "object": drug_id,
                "chunk_id": c["chunk_id"],
                "source": c["source_name"],
                "tier": int(c["tier"]),
                "version_date": vdate,
                "citation": cit,
                "niveau": "",
                "brand_label": brand_name,
                "dosage": dosage,
                "forme": forme,
            })

            group_key = (drug_id, norm_latin(dosage), norm_latin(forme))
            if dosage and forme and len(by_equivalence_group[group_key]) < 15:
                by_equivalence_group[group_key].append((b_id, {
                    "chunk_id": c["chunk_id"],
                    "source": c["source_name"],
                    "tier": int(c["tier"]),
                    "version_date": vdate,
                    "citation": cit,
                    "brand_label": brand_name,
                }))

    for _, members in by_equivalence_group.items():
        if len(members) < 2:
            continue
        first_bid, first_ev = members[0]
        for other_bid, _ in members[1:]:
            if first_bid == other_bid:
                continue
            u, v = sorted([first_bid, other_bid])
            triples.append({
                "subject": u,
                "predicate": "EQUIVALENT_DE",
                "object": v,
                "chunk_id": first_ev["chunk_id"],
                "source": first_ev["source"],
                "tier": first_ev["tier"],
                "version_date": first_ev["version_date"],
                "citation": first_ev["citation"],
                "niveau": "",
            })

    return triples


def _graph_cache_signature(triple_files: list[Path]) -> tuple:
    file_sigs = tuple(
        (str(p), p.stat().st_mtime_ns, p.stat().st_size)
        for p in triple_files
        if p.exists()
    )
    return (policy_fingerprint(), file_sigs)


def load_reasoning_graph(force_reload: bool = False) -> nx.MultiDiGraph:
    """Load the merged Pharmeazor knowledge graph (ANSM + LLM triples + MIPH Nomenclature)."""
    global _cached_graph, _cached_graph_sig
    triple_files = [p for p in TRUSTED_DIRECT_SOURCE_PATHS if p.exists()]
    sig = _graph_cache_signature(triple_files)
    if _cached_graph is not None and not force_reload and _cached_graph_sig == sig:
        return _cached_graph

    chunks = load_chunks(CHUNKS_PATH)
    if ANSM_ENTRIES_PATH.exists():
        chunks.update(load_chunks(ANSM_ENTRIES_PATH))

    valid, _ = load_triples(triple_files, chunks)

    # Hydrate MIPH BRAND_ -> CONTIENT / EQUIVALENT_DE if P4 triples_nomenclature.jsonl isn't present
    nomenclature_file = GRAPH_DIR / "triples_nomenclature.jsonl"
    extra_brand_meta: dict[str, dict] = {}
    if not nomenclature_file.exists():
        miph_triples = _hydrate_miph_nomenclature_triples(CHUNKS_PATH)
        for t in miph_triples:
            if t["predicate"] == "CONTIENT":
                extra_brand_meta[t["subject"]] = {
                    "label": t.pop("brand_label", t["subject"]),
                    "dosage": t.pop("dosage", ""),
                    "forme": t.pop("forme", ""),
                }
            t["triple_id"] = triple_id(t["subject"], t["predicate"], t["object"], t["chunk_id"], t["citation"])
            t["population"] = ""
            t["loaded_from"] = "chunks.jsonl"
            t["origin_file"] = "chunks.jsonl"
            t["provenance_verified"] = False
            t["provenance_status"] = "fallback_unverified"
            valid.append(t)

    facts, _ = dedupe_triples(valid)

    # Phase A gating: block unapproved/unverified/conflicting ANSM INTERAGIT_AVEC evidence;
    # keep non-ANSM / verified non-gated evidence intact.
    filtered_facts = []
    for f in facts:
        if f.get("predicate") != "INTERAGIT_AVEC":
            filtered_facts.append(f)
            continue
        gated_conflict = bool(f.get("_gated_ansm_applicability_conflict"))
        kept_ev = []
        for ev in (f.get("evidence") or []):
            blocked, _reason = is_ansm_interaction_evidence_blocked(
                ev, predicate="INTERAGIT_AVEC", gated_conflict=gated_conflict
            )
            if not blocked:
                kept_ev.append(ev)
        if kept_ev:
            nf = dict(f)
            nf["evidence"] = kept_ev
            nf.pop("_gated_ansm_applicability_conflict", None)
            nf.pop("_gated_ansm_conflict_reason", None)
            filtered_facts.append(nf)
    facts = filtered_facts

    entities = load_entities(ENTITIES_PATH)
    entities.update(extra_brand_meta)
    G = build_graph(facts, entities)
    _cached_graph = G
    _cached_graph_sig = sig
    return G


def _normalize_evidence(ev_list: list[dict] | None) -> list[dict]:
    out = []
    seen = set()
    for e in ev_list or []:
        cid = str(e.get("chunk_id", ""))
        cit = str(e.get("citation", ""))
        sig = (cid, cit)
        if not cid or sig in seen:
            continue
        seen.add(sig)
        out.append({
            "chunk_id": cid,
            "source": str(e.get("source") or e.get("source_name") or ""),
            "tier": int(e.get("tier", 3)),
            "version_date": str(e.get("version_date") or ""),
            "citation": cit,
        })
    return out


def _make_finding(
    rule: str,
    path: list[str],
    conclusion: str,
    niveau_ansm: str | None = None,
    evidence: list[dict] | None = None,
) -> dict:
    return {
        "rule": rule,
        "path": path,
        "conclusion": conclusion,
        "niveau_ansm": niveau_ansm,
        "evidence": _normalize_evidence(evidence),
    }


def _extract_mentions_and_ambiguities(query: str) -> dict:
    """
    Scan query for all surface drug/brand mentions (preserving duplicates like Doliprane + Paralgan),
    flag ambiguous terms, and identify unresolved drug-like queries.
    """
    alias_map, canonical_dcis, ar_map = _load_mappings()
    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)

    mentions: list[dict] = []
    # Match Latin spans longest-first without discarding distinct surface mentions
    masked = f" {q_lat} "
    for alias in sorted(alias_map.keys(), key=len, reverse=True):
        needle = f" {alias} "
        while needle in masked:
            res = resolve_name(alias)
            if res["status"] == "ambiguous":
                return {
                    "mentions": mentions,
                    "drug_ids": [],
                    "ambiguous": res,
                    "unresolved_tokens": [],
                }
            if res["canonical_id"]:
                mentions.append({
                    "surface": alias,
                    "match_type": res["match_type"],
                    "status": res["status"],
                    "canonical_dci": res["canonical_dci"],
                    "canonical_id": res["canonical_id"],
                    "dci_fr": res["dci_fr"],
                })
            masked = masked.replace(needle, " " + ("_" * len(alias)) + " ", 1)

    if re.search(r"[\u0621-\u064A]", q_ar):
        masked_ar = f" {q_ar} "
        for ar_alias in sorted(ar_map.keys(), key=len, reverse=True):
            needle = f" {ar_alias} "
            while needle in masked_ar:
                res = resolve_name(ar_alias)
                if res["canonical_id"]:
                    mentions.append({
                        "surface": ar_alias,
                        "match_type": "arabic",
                        "status": "exact",
                        "canonical_dci": res["canonical_dci"],
                        "canonical_id": res["canonical_id"],
                        "dci_fr": res["dci_fr"],
                    })
                masked_ar = masked_ar.replace(needle, " " + ("_" * len(ar_alias)) + " ", 1)

    # Check remaining unmasked tokens (>= 4 chars) for typos or explicit ambiguities
    stopwords = {
        "quel", "quelle", "quels", "quelles", "pour", "avec", "sans", "dans", "chez",
        "etre", "peut", "pendant", "entre", "selon", "contre", "indications",
        "indication", "posologie", "effets", "indesirables", "interactions",
        "interaction", "grossesse", "enceinte", "medicament", "medicaments",
        "notice", "officielle", "officiel", "associer", "association", "prendre",
        "meme", "temps", "equivalent", "equivalents", "rupture", "stock",
        "algerie", "traitement", "precautions", "precaution", "patient", "adulte",
        "enfant", "femme", "risque", "niveau", "ansm", "thesaurus", "dailymed",
        "nomenclature", "miph", "what", "when", "with", "during", "pregnancy",
        "contraindications", "interactions", "dosage", "effects", "between",
        "ains", "antalgique", "antibiotique", "antihypertenseur", "double", "doublon",
    }
    remaining = [t for t in masked.replace("_", " ").split() if len(t) >= 4 and t not in stopwords]
    ambiguous_res = None
    for tok in remaining:
        res = resolve_name(tok)
        if res["status"] == "ambiguous":
            ambiguous_res = res
            break
        if res["status"] == "fuzzy" and res["canonical_id"]:
            mentions.append({
                "surface": tok,
                "match_type": "fuzzy",
                "status": "fuzzy",
                "canonical_dci": res["canonical_dci"],
                "canonical_id": res["canonical_id"],
                "dci_fr": res["dci_fr"],
                "confidence": res["confidence"],
            })

    seen_ids = []
    for m in mentions:
        if m["canonical_id"] not in seen_ids:
            seen_ids.append(m["canonical_id"])

    return {
        "mentions": mentions,
        "drug_ids": seen_ids,
        "ambiguous": ambiguous_res,
        "unresolved_tokens": remaining,
    }


def _find_brand_nodes_for_mention(G: nx.MultiDiGraph, surface: str, drug_id: str) -> list[str]:
    """Find BRAND_ nodes in G whose label matches the queried surface brand and points to drug_id."""
    s_norm = norm_latin(surface)
    matched = []
    for u, v, d in G.edges(data=True):
        if v == drug_id and d.get("predicate") == "CONTIENT" and u.startswith("BRAND_"):
            lbl = norm_latin(str(G.nodes[u].get("label", "")))
            if s_norm and (lbl == s_norm or lbl.startswith(s_norm + " ") or f" {s_norm} " in f" {lbl} "):
                matched.append(u)
    return matched


def _undirected_edges(G: nx.MultiDiGraph, u: str, v: str, predicate: str) -> list[dict]:
    out = []
    for a, b in ((u, v), (v, u)):
        if G.has_edge(a, b):
            for data in G[a][b].values():
                if data.get("predicate") == predicate:
                    out.append(data)
    return out


# --------------------------------------------------------------------------
# Multi-hop traversals & 4 Symbolic Rule Families (Adapter + Rules Engine)
# --------------------------------------------------------------------------
def rule_doublon_dci(G: nx.MultiDiGraph, mentions: list[dict]) -> list[dict]:
    """Family 2: Detect multiple queried brands/names resolving to the same active substance."""
    by_drug: dict[str, list[dict]] = defaultdict(list)
    for m in mentions:
        by_drug[m["canonical_id"]].append(m)

    findings = []
    for drug_id, group in by_drug.items():
        distinct_surfaces = []
        seen_s = set()
        for m in group:
            if m["surface"] not in seen_s:
                seen_s.add(m["surface"])
                distinct_surfaces.append(m)
        if len(distinct_surfaces) < 2:
            continue

        m1, m2 = distinct_surfaces[0], distinct_surfaces[1]
        b1_nodes = _find_brand_nodes_for_mention(G, m1["surface"], drug_id)
        b2_nodes = _find_brand_nodes_for_mention(G, m2["surface"], drug_id)
        n1 = b1_nodes[0] if b1_nodes else f"ALIAS_{norm_latin(m1['surface']).replace(' ', '_')}"
        n2 = b2_nodes[0] if b2_nodes else f"ALIAS_{norm_latin(m2['surface']).replace(' ', '_')}"

        evs = []
        if b1_nodes:
            evs.extend(G[b1_nodes[0]][drug_id][k]["evidence"][0] for k in G[b1_nodes[0]][drug_id] if G[b1_nodes[0]][drug_id][k].get("evidence"))
        if b2_nodes:
            evs.extend(G[b2_nodes[0]][drug_id][k]["evidence"][0] for k in G[b2_nodes[0]][drug_id] if G[b2_nodes[0]][drug_id][k].get("evidence"))

        dci_lbl = m1.get("dci_fr") or drug_id
        findings.append(_make_finding(
            rule="regle_doublon_dci",
            path=[n1, "CONTIENT", drug_id, "CONTIENT_INV", n2],
            conclusion=(
                f"Doublon de principe actif détecté : '{m1['surface']}' et '{m2['surface']}' "
                f"contiennent tous deux la même DCI ({dci_lbl} / {drug_id}). Risque de surdosage cumulatif."
            ),
            niveau_ansm=None,
            evidence=evs,
        ))
    return findings


def _resolved_labels_for_drugs(
    G: nx.MultiDiGraph,
    mentions: list[dict],
    drug_ids: list[str],
) -> list[str]:
    labels: list[str] = []
    for did in drug_ids:
        if did in G:
            lbl = G.nodes[did].get("label")
            if lbl:
                labels.append(str(lbl))
        for m in mentions:
            if m.get("canonical_id") == did:
                for k in ("dci_fr", "canonical_dci"):
                    if m.get(k):
                        labels.append(str(m[k]))
    seen = set()
    out = []
    for x in labels:
        lx = x.strip().lower()
        if lx and lx not in seen:
            seen.add(lx)
            out.append(x)
    return out


def _filter_edge_evidence_for_query(
    ed: dict,
    resolved_labels: list[str],
    *,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> list[dict]:
    """Query-time Phase A gate + applicability evaluation (protects prebuilt/reloaded graphs too)."""
    evs = ed.get("evidence") or []
    if not evs:
        return []
    conflict_flag = bool(ed.get("gated_ansm_applicability_conflict"))
    conflict_calc, _ = applicability_scope_conflict(evs)
    gated_conflict = conflict_flag or conflict_calc

    allowed_evs: list[dict] = []
    for ev in evs:
        blocked, _reason = is_ansm_interaction_evidence_blocked(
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
        allowed_evs.append(ev)
    return allowed_evs


def rule_heritage_et_interaction(
    G: nx.MultiDiGraph,
    mentions: list[dict],
    drug_ids: list[str],
    *,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> list[dict]:
    """
    Family 1 (Héritage Classe -> Substance) + multi-hop Brand -> DCI -> Classe -> Interaction (2-3 hops).
    Strictly preserves ANSM `niveau` and enforces Phase A gating & applicability.
    """
    if len(drug_ids) < 2:
        return []

    findings = []
    brand_by_drug: dict[str, str | None] = {}
    for m in mentions:
        if m["match_type"] == "brand" and m["canonical_id"] not in brand_by_drug:
            bn = _find_brand_nodes_for_mention(G, m["surface"], m["canonical_id"])
            brand_by_drug[m["canonical_id"]] = bn[0] if bn else None

    for i in range(len(drug_ids)):
        for j in range(i + 1, len(drug_ids)):
            d_a, d_b = drug_ids[i], drug_ids[j]
            if d_a == d_b:
                continue

            pair_labels = _resolved_labels_for_drugs(G, mentions, [d_a, d_b])
            b_a = brand_by_drug.get(d_a)
            b_b = brand_by_drug.get(d_b)

            def _wrap_brand_path(core_path: list[str], evs: list[dict]) -> tuple[list[str], list[dict]]:
                p = list(core_path)
                e = list(evs)
                if b_a and G.has_edge(b_a, d_a):
                    p = [b_a, "CONTIENT"] + p
                    for data in G[b_a][d_a].values():
                        if data.get("predicate") == "CONTIENT":
                            e.extend(data.get("evidence", [])[:1])
                            break
                if b_b and G.has_edge(b_b, d_b):
                    p = p + ["CONTIENT_INV", b_b]
                    for data in G[b_b][d_b].values():
                        if data.get("predicate") == "CONTIENT":
                            e.extend(data.get("evidence", [])[:1])
                            break
                return p, e

            # 1. Direct DRUG <-> DRUG interaction
            for ed in _undirected_edges(G, d_a, d_b, "INTERAGIT_AVEC"):
                allowed_evs = _filter_edge_evidence_for_query(
                    ed, pair_labels,
                    dose_mg_per_day=dose_mg_per_day,
                    clinical_context_codes=clinical_context_codes,
                )
                if not allowed_evs:
                    continue
                lvl = ed.get("niveau")
                p, e = _wrap_brand_path([d_a, "INTERAGIT_AVEC", d_b], allowed_evs)
                findings.append(_make_finding(
                    rule="traversee_interaction_directe",
                    path=p,
                    conclusion=f"Interaction directe entre {d_a} et {d_b} (niveau ANSM : {lvl}).",
                    niveau_ansm=lvl,
                    evidence=e,
                ))

            # Classes of d_a and d_b via MEMBRE_DE
            cls_a = [
                (cls_id, data.get("evidence", []))
                for _, cls_id, data in G.out_edges(d_a, data=True)
                if data.get("predicate") == "MEMBRE_DE"
            ] if d_a in G else []
            cls_b = [
                (cls_id, data.get("evidence", []))
                for _, cls_id, data in G.out_edges(d_b, data=True)
                if data.get("predicate") == "MEMBRE_DE"
            ] if d_b in G else []

            # 2. 2-hop: d_a -> MEMBRE_DE -> cls_x <-> INTERAGIT_AVEC <-> d_b (and symmetric)
            for ca, ev_ca in cls_a:
                for ed in _undirected_edges(G, ca, d_b, "INTERAGIT_AVEC"):
                    allowed_evs = _filter_edge_evidence_for_query(
                        ed, pair_labels,
                        dose_mg_per_day=dose_mg_per_day,
                        clinical_context_codes=clinical_context_codes,
                    )
                    if not allowed_evs:
                        continue
                    lvl = ed.get("niveau")
                    p, e = _wrap_brand_path(
                        [d_a, "MEMBRE_DE", ca, "INTERAGIT_AVEC", d_b],
                        ev_ca[:1] + allowed_evs,
                    )
                    findings.append(_make_finding(
                        rule="regle_heritage_classe",
                        path=p,
                        conclusion=(
                            f"Interaction héritée par classe : {d_a} appartient à {ca}, qui interagit "
                            f"avec {d_b} (niveau ANSM : {lvl})."
                        ),
                        niveau_ansm=lvl,
                        evidence=e,
                    ))

            for cb, ev_cb in cls_b:
                for ed in _undirected_edges(G, d_a, cb, "INTERAGIT_AVEC"):
                    allowed_evs = _filter_edge_evidence_for_query(
                        ed, pair_labels,
                        dose_mg_per_day=dose_mg_per_day,
                        clinical_context_codes=clinical_context_codes,
                    )
                    if not allowed_evs:
                        continue
                    lvl = ed.get("niveau")
                    p, e = _wrap_brand_path(
                        [d_a, "INTERAGIT_AVEC", cb, "MEMBRE_DE_INV", d_b],
                        allowed_evs + ev_cb[:1],
                    )
                    findings.append(_make_finding(
                        rule="regle_heritage_classe",
                        path=p,
                        conclusion=(
                            f"Interaction héritée par classe : {d_b} appartient à {cb}, qui interagit "
                            f"avec {d_a} (niveau ANSM : {lvl})."
                        ),
                        niveau_ansm=lvl,
                        evidence=e,
                    ))

            # 3. 3-hop: d_a -> MEMBRE_DE -> ca <-> INTERAGIT_AVEC <-> cb <- MEMBRE_DE <- d_b
            for ca, ev_ca in cls_a:
                for cb, ev_cb in cls_b:
                    if ca == cb:
                        continue
                    for ed in _undirected_edges(G, ca, cb, "INTERAGIT_AVEC"):
                        allowed_evs = _filter_edge_evidence_for_query(
                            ed, pair_labels,
                            dose_mg_per_day=dose_mg_per_day,
                            clinical_context_codes=clinical_context_codes,
                        )
                        if not allowed_evs:
                            continue
                        lvl = ed.get("niveau")
                        p, e = _wrap_brand_path(
                            [d_a, "MEMBRE_DE", ca, "INTERAGIT_AVEC", cb, "MEMBRE_DE_INV", d_b],
                            ev_ca[:1] + allowed_evs + ev_cb[:1],
                        )
                        findings.append(_make_finding(
                            rule="regle_heritage_classe",
                            path=p,
                            conclusion=(
                                f"Interaction multi-sauts héritée entre classes : {d_a} ({ca}) et {d_b} ({cb}) "
                                f"— niveau ANSM : {lvl}."
                            ),
                            niveau_ansm=lvl,
                            evidence=e,
                        ))

    # Deduplicate by (rule, tuple(path), niveau_ansm) and sort by ANSM severity
    uniq: dict[tuple, dict] = {}
    for f in findings:
        key = (f["rule"], tuple(f["path"]), f["niveau_ansm"])
        if key not in uniq:
            uniq[key] = f

    return sorted(
        uniq.values(),
        key=lambda f: LEVEL_RANK.get(f["niveau_ansm"] or "", 99),
    )


def rule_classe_grossesse(
    G: nx.MultiDiGraph,
    drug_ids: list[str],
    rag_chunks: list[dict],
) -> list[dict]:
    """Family 3: Pregnancy contraindications from graph CONTRE_INDIQUE_DANS + class rules (AINS, IEC, ARA2)."""
    findings = []
    preg_re = re.compile(r"pregnan|grossesse|trimester|trimestre|gestation|foet|fet|6.?me\s+mois|24\s+semaines", re.I)
    sensitive_classes = {
        "CLS_anti_inflammatoires_non_steroidiens": (
            "Contre-indication de classe (AINS) pendant la grossesse : les AINS sont contre-indiqués "
            "à partir du 6e mois de grossesse (au-delà de 24 semaines d'aménorrhée)."
        ),
        "CLS_inhibiteurs_de_l_enzyme_de_conversion": (
            "Contre-indication de classe (IEC) pendant la grossesse : contre-indiqués aux 2e et 3e trimestres (toxicité fœtale)."
        ),
        "CLS_antagonistes_des_recepteurs_de_l_angiotensine_ii": (
            "Contre-indication de classe (ARA2) pendant la grossesse : contre-indiqués aux 2e et 3e trimestres."
        ),
    }

    for drug_id in drug_ids:
        if drug_id not in G:
            continue

        # 1. Direct graph CONTRE_INDIQUE_DANS edges related to pregnancy
        for _, obj, data in G.out_edges(drug_id, data=True):
            if data.get("predicate") == "CONTRE_INDIQUE_DANS":
                evs = data.get("evidence", [])
                if preg_re.search(obj) or any(preg_re.search(e.get("citation", "")) for e in evs):
                    findings.append(_make_finding(
                        rule="regle_classe_grossesse",
                        path=[drug_id, "CONTRE_INDIQUE_DANS", obj],
                        conclusion=f"Contre-indication grossesse documentée pour {drug_id} ({obj}).",
                        niveau_ansm=None,
                        evidence=evs,
                    ))

        # 2. Class-based pregnancy rule (MEMBRE_DE -> AINS / IEC / ARA2)
        for _, cls_id, data in G.out_edges(drug_id, data=True):
            if data.get("predicate") == "MEMBRE_DE" and cls_id in sensitive_classes:
                evs = list(data.get("evidence", [])[:1])
                # Attach pregnancy-specific clinical chunk evidence (Tier 1 ANPP / DailyMed / EMA)
                for c in rag_chunks:
                    if preg_re.search(c.get("text", "")):
                        evs.append({
                            "chunk_id": c["chunk_id"],
                            "source": c.get("source_name", ""),
                            "tier": int(c.get("tier", 3)),
                            "version_date": str(c.get("version_date") or c.get("collected") or ""),
                            "citation": c.get("text", "")[:260].strip(),
                        })
                        break
                findings.append(_make_finding(
                    rule="regle_classe_grossesse",
                    path=[drug_id, "MEMBRE_DE", cls_id, "CONTRE_INDIQUE_DANS", "CI_grossesse"],
                    conclusion=sensitive_classes[cls_id],
                    niveau_ansm=None,
                    evidence=evs,
                ))

    return findings


def rule_substitution_equivalent(
    G: nx.MultiDiGraph,
    mentions: list[dict],
    drug_ids: list[str],
) -> list[dict]:
    """Family 4: Find registered Algerian equivalents (EQUIVALENT_DE / CONTIENT same DCI)."""
    findings = []
    brand_mentions = [m for m in mentions if m["match_type"] == "brand"]

    for drug_id in drug_ids:
        if drug_id not in G:
            continue

        target_brand_node = None
        for m in brand_mentions:
            if m["canonical_id"] == drug_id:
                b_nodes = _find_brand_nodes_for_mention(G, m["surface"], drug_id)
                if b_nodes:
                    target_brand_node = b_nodes[0]
                    break

        # 1. Direct EQUIVALENT_DE edges from target_brand_node
        if target_brand_node and target_brand_node in G:
            equivalents = []
            evs = []
            for u, v, data in list(G.out_edges(target_brand_node, data=True)) + list(G.in_edges(target_brand_node, data=True)):
                if data.get("predicate") == "EQUIVALENT_DE":
                    other = v if u == target_brand_node else u
                    lbl = G.nodes[other].get("label", other)
                    if other not in [x[0] for x in equivalents]:
                        equivalents.append((other, lbl))
                        evs.extend(data.get("evidence", [])[:1])
            if equivalents:
                findings.append(_make_finding(
                    rule="regle_substitution_equivalent",
                    path=[target_brand_node, "EQUIVALENT_DE", equivalents[0][0]],
                    conclusion=(
                        f"Équivalents enregistrés pour {G.nodes[target_brand_node].get('label', target_brand_node)} "
                        f"({drug_id}) : {', '.join(lbl for _, lbl in equivalents[:6])}."
                    ),
                    niveau_ansm=None,
                    evidence=evs,
                ))
                continue

        # 2. Fallback via CONTIENT (all BRAND_ nodes containing the same drug_id)
        brand_nodes = [
            (u, G.nodes[u].get("label", u), data.get("evidence", []))
            for u, v, data in G.in_edges(drug_id, data=True)
            if v == drug_id and data.get("predicate") == "CONTIENT" and u.startswith("BRAND_")
        ]
        if len(brand_nodes) >= 2:
            b_from = target_brand_node or brand_nodes[0][0]
            others = [b for b in brand_nodes if b[0] != b_from]
            evs = []
            for _, _, e in others[:4]:
                evs.extend(e[:1])
            findings.append(_make_finding(
                rule="regle_substitution_equivalent",
                path=[b_from, "CONTIENT", drug_id, "CONTIENT_INV", others[0][0]],
                conclusion=(
                    f"Spécialités enregistrées partageant la même DCI ({drug_id}) : "
                    f"{', '.join(lbl for _, lbl, _ in others[:6])}."
                ),
                niveau_ansm=None,
                evidence=evs,
            ))

    return findings


def _traverse_clinical_graph(G: nx.MultiDiGraph, drug_ids: list[str], query: str) -> list[dict]:
    """Collect TRAITE and CONTRE_INDIQUE_DANS graph paths for clinical queries."""
    targets, _ = detect_section_targets(query)
    want_ind = "indications" in targets or not targets
    want_ci = "contre" in targets or not targets
    findings = []

    for did in drug_ids:
        if did not in G:
            continue
        for _, obj, data in G.out_edges(did, data=True):
            pred = data.get("predicate")
            if pred == "TRAITE" and want_ind:
                findings.append(_make_finding(
                    rule="traversee_graphe_indication",
                    path=[did, "TRAITE", obj],
                    conclusion=f"{did} est indiqué pour : {G.nodes[obj].get('label', obj)}.",
                    niveau_ansm=None,
                    evidence=data.get("evidence", []),
                ))
            elif pred == "CONTRE_INDIQUE_DANS" and want_ci:
                findings.append(_make_finding(
                    rule="traversee_graphe_contre_indication",
                    path=[did, "CONTRE_INDIQUE_DANS", obj],
                    conclusion=f"{did} est contre-indiqué dans : {G.nodes[obj].get('label', obj)}.",
                    niveau_ansm=None,
                    evidence=data.get("evidence", []),
                ))
    return findings[:10]


def _load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def _save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _synthesize_deterministic(
    query: str,
    status: str,
    findings: list[dict],
    rag_chunks: list[dict],
) -> str:
    if status == "no_conclusion":
        return (
            "Aucune relation d'interaction n'a été trouvée dans le graphe de connaissances ni dans les extraits "
            f"récupérés pour répondre avec certitude à cette question.\n{SAFETY_NOTICE}"
        )

    lines = []
    for f in findings[:8]:
        lvl_txt = f" [Niveau ANSM : {f['niveau_ansm']}]" if f.get("niveau_ansm") else ""
        cits = ", ".join(f"[{e['source']} | {e['chunk_id']}]" for e in f.get("evidence", [])[:2])
        lines.append(f"- ({f['rule']}){lvl_txt} {f['conclusion']} {cits}".strip())

    if not lines and rag_chunks:
        top = rag_chunks[0]
        lines.append(
            f"- Extrait documentaire ({top.get('drug')} — {top.get('section')}) : "
            f"{str(top.get('text', ''))[:280].strip()} [{top.get('source_name')} | {top.get('chunk_id')}]"
        )

    lines.append(f"\nRappel sécurité : {SAFETY_NOTICE}")
    return "\n".join(lines)


def _synthesize_with_llm(
    query: str,
    findings: list[dict],
    rag_chunks: list[dict],
    use_cache: bool = True,
) -> str:
    _load_dotenv()
    payload_ctx = {
        "symbolic_findings": findings[:12],
        "rag_excerpts": [
            {
                "chunk_id": c.get("chunk_id"),
                "source": c.get("source_name"),
                "tier": c.get("tier"),
                "version_date": c.get("version_date"),
                "section": c.get("section"),
                "drug": c.get("drug"),
                "text": str(c.get("text", ""))[:800],
            }
            for c in rag_chunks[:5]
        ],
        "safety_notice": SAFETY_NOTICE,
    }
    prompt_hash = hashlib.sha256(REASONING_SYSTEM_PROMPT.encode("utf-8")).hexdigest()[:16]
    cache_key = hashlib.sha256(
        json.dumps(
            {
                "model": MODEL_NAME,
                "query": query.strip(),
                "ctx": payload_ctx,
                "policy_fp": policy_fingerprint(),
                "prompt_fp": prompt_hash,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    cache = _load_cache() if use_cache else {}
    if use_cache and cache_key in cache:
        return cache[cache_key]

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY manquante dans .env")

    body = {
        "model": MODEL_NAME,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": REASONING_SYSTEM_PROMPT},
            {"role": "user", "content": f"DONNÉES SYMBOLIQUES & PREUVES :\n{json.dumps(payload_ctx, ensure_ascii=False, indent=1)}\n\nQUESTION :\n{query}"},
        ],
    }
    req = urllib.request.Request(
        GROQ_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Pharmeazor-Reasoning/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    answer = data["choices"][0]["message"]["content"]

    if use_cache:
        cache[cache_key] = answer
        _save_cache(cache)
    return answer


def reason_and_answer(
    query: str,
    k: int = 5,
    use_llm: bool = True,
    use_cache: bool = True,
    graph: nx.MultiDiGraph | None = None,
    dose_mg_per_day: float | None = None,
    clinical_context_codes: list[str] | None = None,
) -> dict:
    """
    Main neuro-symbolic reasoning entrypoint (Semaine 4 - P5).
    Returns:
      answer, status ("answered" | "no_conclusion" | "ambiguous" | "out_of_scope"),
      resolved_drugs, symbolic_findings ([{rule, path, conclusion, niveau_ansm, evidence}]),
      citations, safety_notice
    """
    G = graph if graph is not None else load_reasoning_graph()
    ext_rules = _get_external_rules_module()

    parsed = _extract_mentions_and_ambiguities(query)
    mentions = parsed["mentions"]
    drug_ids = parsed["drug_ids"]
    ambiguous = parsed["ambiguous"]

    # 1. Explicit ambiguity handling (never guess silently)
    if ambiguous is not None:
        cands_str = ", ".join(c["dci"] for c in ambiguous.get("candidates", []))
        return {
            "query": query,
            "status": "ambiguous",
            "answer": (
                f"{ambiguous.get('warning')} Candidats possibles : {cands_str}. "
                f"Veuillez préciser la molécule exacte.\n{SAFETY_NOTICE}"
            ),
            "resolved_drugs": [],
            "symbolic_findings": [],
            "citations": [],
            "safety_notice": SAFETY_NOTICE,
            "ambiguous_candidates": ambiguous.get("candidates", []),
        }

    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)
    src_filter = detect_source_filter(query)
    _, is_clinical = detect_section_targets(query)
    is_class_meta = src_filter == "ansm" or any(t in q_lat for t in CLASS_OR_META_TERMS)

    # 2. Out-of-scope / missing clinical RCP guardrails
    if drug_ids and set(drug_ids).issubset(NO_CLINICAL_RCP_DRUGS):
        if is_clinical or any(w in q_lat for w in ("notice", "rcp", "posologie", "effets", "contre", "indications")):
            return {
                "query": query,
                "status": "out_of_scope",
                "answer": (
                    "Le néfopam ne dispose d'aucun RCP clinique (DailyMed, EMA ou ANPP) dans le corpus "
                    f"Pharmeazor (couvert uniquement par la Nomenclature MIPH).\n{SAFETY_NOTICE}"
                ),
                "resolved_drugs": drug_ids,
                "symbolic_findings": [],
                "citations": [],
                "safety_notice": SAFETY_NOTICE,
            }

    if not drug_ids and not is_class_meta:
        return {
            "query": query,
            "status": "out_of_scope",
            "answer": (
                "Aucun médicament du catalogue des 40 substances Pharmeazor n'a été reconnu dans cette "
                f"question. Impossible de conclure sans source du périmètre.\n{SAFETY_NOTICE}"
            ),
            "resolved_drugs": [],
            "symbolic_findings": [],
            "citations": [],
            "safety_notice": SAFETY_NOTICE,
        }

    # 3. Hybrid RAG enrichment (filter unreviewed ANSM interaction chunks)
    raw_rag_chunks = hybrid_search(query, k=k)
    rag_chunks, blocked_ansm_rag = filter_safe_rag_chunks(raw_rag_chunks)

    # 4. Run symbolic rules & multi-hop graph traversals
    symbolic_findings: list[dict] = []

    if ext_rules is not None and hasattr(ext_rules, "run_all_rules"):
        # Optional integration if P3 rules_engine.py is merged later
        symbolic_findings.extend(ext_rules.run_all_rules(G, query, drug_ids))

    # Family 2: Doublon DCI
    symbolic_findings.extend(rule_doublon_dci(G, mentions))

    # Family 1 + multi-hop: Class inheritance & Brand -> DCI -> Interaction
    is_interaction_q = (len(drug_ids) >= 2) or any(w in q_lat or w in q_ar for w in INTERACTION_KEYWORDS)
    if len(drug_ids) >= 2:
        symbolic_findings.extend(
            rule_heritage_et_interaction(
                G,
                mentions,
                drug_ids,
                dose_mg_per_day=dose_mg_per_day,
                clinical_context_codes=clinical_context_codes,
            )
        )

    # Family 3: Class / Pregnancy
    if any(w in q_lat or w in q_ar for w in PREGNANCY_KEYWORDS):
        symbolic_findings.extend(rule_classe_grossesse(G, drug_ids, rag_chunks))

    # Family 4: Substitution / EQUIVALENT_DE
    if any(w in q_lat or w in q_ar for w in SUBSTITUTION_KEYWORDS):
        symbolic_findings.extend(rule_substitution_equivalent(G, mentions, drug_ids))

    # General graph indications / contraindications when single drug clinical query
    if len(drug_ids) == 1 and not symbolic_findings and not (is_interaction_q and (src_filter == "ansm" or (blocked_ansm_rag and not rag_chunks))):
        symbolic_findings.extend(_traverse_clinical_graph(G, drug_ids, query))

    # 5. Abstention check: interaction question with 0 approved interaction findings
    has_interaction_or_dup = any(
        f["rule"] in ("traversee_interaction_directe", "regle_heritage_classe", "regle_doublon_dci")
        for f in symbolic_findings
    )
    if is_interaction_q and len(drug_ids) >= 2 and not has_interaction_or_dup:
        return {
            "query": query,
            "status": "no_conclusion",
            "answer": _synthesize_deterministic(query, "no_conclusion", [], []),
            "resolved_drugs": drug_ids,
            "symbolic_findings": [],
            "citations": [],
            "safety_notice": SAFETY_NOTICE,
        }

    # Prevent unreviewed ANSM interaction RAG fallback when ANSM is targeted or no safe chunks remain
    if is_interaction_q and not has_interaction_or_dup and not symbolic_findings and (src_filter == "ansm" or (blocked_ansm_rag and not rag_chunks)):
        return {
            "query": query,
            "status": "no_conclusion",
            "answer": _synthesize_deterministic(query, "no_conclusion", [], []),
            "resolved_drugs": drug_ids,
            "symbolic_findings": [],
            "citations": [],
            "safety_notice": SAFETY_NOTICE,
        }

    if not symbolic_findings and not rag_chunks:
        return {
            "query": query,
            "status": "no_conclusion",
            "answer": _synthesize_deterministic(query, "no_conclusion", [], []),
            "resolved_drugs": drug_ids,
            "symbolic_findings": [],
            "citations": [],
            "safety_notice": SAFETY_NOTICE,
        }

    # Collect flat deduplicated citations from symbolic findings + RAG chunks
    citations = []
    seen_cids = set()
    for f in symbolic_findings:
        for ev in f.get("evidence", []):
            if ev["chunk_id"] not in seen_cids:
                seen_cids.add(ev["chunk_id"])
                citations.append(ev)
    for c in rag_chunks:
        cid = str(c.get("chunk_id", ""))
        if cid and cid not in seen_cids:
            seen_cids.add(cid)
            citations.append({
                "chunk_id": cid,
                "source": str(c.get("source_name", "")),
                "tier": int(c.get("tier", 3)),
                "version_date": str(c.get("version_date") or c.get("collected") or ""),
                "citation": str(c.get("text", ""))[:240].strip(),
            })

    status = "answered"
    if use_llm:
        answer = _synthesize_with_llm(query, symbolic_findings, rag_chunks, use_cache=use_cache)
    else:
        answer = _synthesize_deterministic(query, status, symbolic_findings, rag_chunks)

    return {
        "query": query,
        "status": status,
        "answer": answer,
        "resolved_drugs": drug_ids,
        "symbolic_findings": symbolic_findings,
        "citations": citations,
        "safety_notice": SAFETY_NOTICE,
    }


if __name__ == "__main__":
    demo_queries = [
        "Peut-on associer Voltarene et Losartan ? Quel est le niveau d'interaction ANSM ?",
        "Peut-on prendre Doliprane et Paralgan en même temps ?",
        "Quelles sont les contre-indications de l'ibuprofène pendant la grossesse ?",
        "Quels équivalents enregistrés pour Amlor ?",
        "Peut-on associer paracétamol et amoxicilline ?",
    ]
    for dq in demo_queries:
        print("\n" + "=" * 80)
        print("Q:", dq)
        out = reason_and_answer(dq, use_llm=False)
        print("STATUS:", out["status"], "| DRUGS:", out["resolved_drugs"])
        print("FINDINGS:", len(out["symbolic_findings"]))
        print(out["answer"])

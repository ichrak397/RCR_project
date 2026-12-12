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
import time
import urllib.error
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
    detect_greeting,
    detect_section_targets,
    detect_source_filter,
    detect_symptom_intent,
    norm_arabic,
    norm_drug_key,
    norm_latin,
    resolve_name,
    resolve_therapeutic_class,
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
from src.week5_adapters import (
    build_trace,
    collect_alternate_version_chunks,
    detect_and_run_clinical_tools,
    format_trace_json,
    format_trace_markdown,
    get_integration_status,
    verify_citations_and_conflicts,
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

SUPPLEMENT_KEYWORDS = {
    "magnesium", "vitamine", "vitamines", "vitamin", "vitamins",
    "complement alimentaire", "complements alimentaires",
    "oligoelement", "oligoelements", "zinc", "fer", "calcium",
    "omega", "probiotique", "probiotiques", "phytotherapie",
}

REASONING_SYSTEM_PROMPT = """Tu es Pharmeazor, un assistant de raisonnement clinique neuro-symbolique rigoureux.
Tu reçois :
1. Les RÈGLES SYMBOLIQUES et TRAVERSÉES DE GRAPHE déjà déduites de manière déterministe (champs `rule`, `path`, `conclusion`, `niveau_ansm`, `evidence`).
2. Des EXTRAITS DOCUMENTAIRES (RAG) pour compléter les preuves citables.

Règles impératives :
- Ne contredis JAMAIS les conclusions et niveaux ANSM des faits symboliques fournis.
- Conserve EXACTEMENT tout niveau ANSM (`contre_indication`, `association_deconseillee`, `precaution_emploi`, `a_prendre_en_compte`) présent dans `niveau_ansm`.
- N'invente JAMAIS de fait, de dose, d'interaction ou de citation absent des preuves fournies. Chaque chiffre cité (dose, durée, seuil, âge) doit figurer mot pour mot dans les extraits ou faits fournis.
- Cite systématiquement chaque preuve utilisée avec son `source` et son `chunk_id` (format exact : `[source | chunk_id]`).
- Réponds dans la langue de la question (français, anglais ou arabe).
- Structure OBLIGATOIREMENT ta réponse de façon concise et claire en 4 points numérotés :
  1. **Réponse courte** : verdict direct et actionnable (ou niveau ANSM exact / équivalent / refus motivé).
  2. **Explication simple** : justification clinique claire s'appuyant uniquement sur les faits symboliques et extraits fournis.
  3. **Sources** : liste des preuves exactes `[source | chunk_id]` utilisées.
  4. **Niveau de confiance et limites** : rappelle explicitement les limites du corpus (et qu'« aucune interaction trouvée » dans le graphe ne signifie jamais « sans risque »).
"""

_cached_graph: nx.MultiDiGraph | None = None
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


def load_reasoning_graph(force_reload: bool = False) -> nx.MultiDiGraph:
    """Load the merged Pharmeazor knowledge graph (ANSM + LLM triples + MIPH Nomenclature)."""
    global _cached_graph
    if _cached_graph is not None and not force_reload:
        return _cached_graph

    triple_files = [
        p for p in sorted(GRAPH_DIR.glob("triples_*.jsonl"))
        if not p.name.endswith("_rejected.jsonl") and p.name != "sample_triples.jsonl"
    ]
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
            valid.append(t)

    facts, _ = dedupe_triples(valid)
    entities = load_entities(ENTITIES_PATH)
    entities.update(extra_brand_meta)
    G = build_graph(facts, entities)
    _cached_graph = G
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
        "cockcroft", "gault", "clairance", "creatinine", "renal", "renale", "umol",
        "openfda", "effective", "boxed", "warning", "label", "version", "versions",
        "mise", "jour", "conflit", "contradiction", "hierarchie", "surdosage",
        "quotidienne", "quotidien", "poids", "homme", "patiente", "historique",
        "recente", "recent", "compare", "comparer", "difference", "dose", "maximale",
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
def rule_doublon_dci(G: nx.MultiDiGraph, mentions: list[dict], query: str = "") -> list[dict]:
    """Family 2: Detect multiple queried brands/names resolving to the same active substance."""
    by_drug: dict[str, list[dict]] = defaultdict(list)
    for m in mentions:
        by_drug[m["canonical_id"]].append(m)

    q_norm = norm_latin(query) if query else ""
    q_raw_low = query.lower() if query else ""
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
        s1, s2 = re.escape(m1["surface"]), re.escape(m2["surface"])
        # Ignore explanatory parenthetical apposition such as "cotrimoxazole (Bactrim)"
        if q_raw_low and (
            re.search(rf"\b{s1}\s*\(\s*{s2}\s*\)", q_raw_low)
            or re.search(rf"\b{s2}\s*\(\s*{s1}\s*\)", q_raw_low)
            or re.search(rf"\b{s1}\s*\(\s*{s2}\s*\)", q_norm)
            or re.search(rf"\b{s2}\s*\(\s*{s1}\s*\)", q_norm)
        ):
            continue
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


def rule_heritage_et_interaction(
    G: nx.MultiDiGraph,
    mentions: list[dict],
    drug_ids: list[str],
) -> list[dict]:
    """
    Family 1 (Héritage Classe -> Substance) + multi-hop Brand -> DCI -> Classe -> Interaction (2-3 hops).
    Strictly preserves ANSM `niveau`.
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
                lvl = ed.get("niveau")
                p, e = _wrap_brand_path([d_a, "INTERAGIT_AVEC", d_b], ed.get("evidence", []))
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
                    lvl = ed.get("niveau")
                    p, e = _wrap_brand_path(
                        [d_a, "MEMBRE_DE", ca, "INTERAGIT_AVEC", d_b],
                        ev_ca[:1] + ed.get("evidence", []),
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
                    lvl = ed.get("niveau")
                    p, e = _wrap_brand_path(
                        [d_a, "INTERAGIT_AVEC", cb, "MEMBRE_DE_INV", d_b],
                        ed.get("evidence", []) + ev_cb[:1],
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
                        lvl = ed.get("niveau")
                        p, e = _wrap_brand_path(
                            [d_a, "MEMBRE_DE", ca, "INTERAGIT_AVEC", cb, "MEMBRE_DE_INV", d_b],
                            ev_ca[:1] + ed.get("evidence", []) + ev_cb[:1],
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


def build_greeting_response(lang: str = "fr") -> str:
    """Instant welcoming response for greetings without wasting LLM/RAG budget."""
    if lang == "en":
        return (
            "Hello. I am **Pharmeazor**, your evidence-grounded pharmaceutical assistant (40 essential medicines in Algeria).\n\n"
            "I can help you check:\n"
            "- **ANSM drug interactions** and contraindications (e.g., *Voltarene + Cozaar*)\n"
            "- **MIPH registered equivalents** and active-ingredient duplicates (*Doliprane + Paralgan*, *Amlor*)\n"
            "- **Therapeutic classes** (*NSAIDs / AINS*, *antibiotics*, *ACE inhibitors*), pregnancy/renal precautions, and max daily doses."
        )
    if lang == "ar":
        return (
            "مرحباً بكم في **Pharmeazor**، المساعد الصيدلاني الموثق (40 دواءً أساسياً في السوق الجزائرية).\n\n"
            "يمكنني مساعدتكم في التحقق من:\n"
            "- **التفاعلات الدوائية وموانع الاستعمال** وفق المصادر الرسمية (ANSM / ANPP / EMA)\n"
            "- **البدائل المسجلة** في مدونة MIPH وكشف تكرار المادة الفعالة\n"
            "- **الأصناف العلاجية** والاحتياطات لدى الحامل أو مرضى الكلى وحساب الجرعة القصوى."
        )
    return (
        "Bonjour. Je suis **Pharmeazor**, votre assistant d'information pharmaceutique sourcé (40 DCI du marché algérien).\n\n"
        "Vous pouvez me demander de vérifier :\n"
        "- **Les interactions médicamenteuses ANSM** et contre-indications (ex. *Voltarène + Cozaar*)\n"
        "- **Les équivalents enregistrés MIPH** et doublons de principe actif (*Doliprane + Paralgan*, *Amlor*)\n"
        "- **Les classes thérapeutiques** (*AINS*, *antibiotiques*, *IEC/ARA II*), les précautions grossesse/rein et les doses maximales."
    )


def build_symptom_refusal_response(symp: dict[str, str]) -> str:
    """Empathetic, clinically safe refusal when the user describes a personal symptom without a drug."""
    label = symp.get("symptom_label", "vos symptômes")
    lang = symp.get("language", "fr")
    if lang == "en":
        return (
            f"I understand you are experiencing **{label}**. However, Pharmeazor is a documentary verification tool "
            "and cannot establish a medical diagnosis or recommend a treatment.\n\n"
            "Please consult a **pharmacist or physician** to evaluate your symptoms. If you are already taking a "
            "medication from the catalogue, you can mention its name so I can check its official adverse effects or interactions."
        )
    if lang == "ar":
        return (
            f"أتفهم معاناتك من **{label}**، لكن Pharmeazor أداة للتحقق التوثيقي فقط ولا يمكنه تقديم تشخيص طبي أو وصف دواء.\n\n"
            "يُرجى استشارة **طبيب أو صيدلي** لتقييم حالتك. وإذا كنت تتناول دواءً حالياً، يمكنك ذكر اسمه للتحقق من آثاره الجانبية أو تفاعلاته من النشرات الرسمية."
        )
    return (
        f"Je comprends que vous ressentez : **{label}**. Pharmeazor étant un outil documentaire de vérification "
        "pharmaceutique, il ne peut pas poser de diagnostic médical ni conseiller ou prescrire un médicament pour soulager un symptôme.\n\n"
        "**Conduite recommandée :** demandez conseil à un **pharmacien** ou consultez un **médecin** (en urgence si les symptômes sont intenses ou persistants). "
        "Si vous prenez déjà un médicament, vous pouvez indiquer son nom afin que je vérifie ses effets indésirables ou interactions dans les sources officielles."
    )


def traverse_therapeutic_class(
    G: nx.MultiDiGraph | None,
    resolved_classes: list[dict],
) -> tuple[list[dict], list[str]]:
    """
    Traverse the knowledge graph for matched therapeutic classes:
    CLS_* <- MEMBRE_DE <- DRUG_* <- CONTIENT <- BRAND_* plus class-level ANSM rules.
    Returns (findings, catalogued_drug_ids).
    """
    if G is None or not resolved_classes:
        return [], []

    ent_by_class: dict[str, list[str]] = defaultdict(list)
    if ENTITIES_PATH.exists():
        import csv
        with ENTITIES_PATH.open("r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                did = str(row.get("drug_id") or "").strip()
                tc = str(row.get("therapeutic_class") or "").strip()
                if did and tc:
                    ent_by_class[tc].append(did)

    findings: list[dict] = []
    found_drugs: list[str] = []

    for cls_info in resolved_classes:
        if not cls_info.get("in_catalogue"):
            continue
        cls_label = str(cls_info["label"])
        cls_ids = [cid for cid in cls_info.get("cls_ids", []) if cid in G]

        member_drugs: list[tuple[str, str, list[dict]]] = []
        seen_dids: set[str] = set()
        for cid in cls_ids:
            for u, v, data in G.in_edges(cid, data=True):
                if v == cid and data.get("predicate") == "MEMBRE_DE" and u.startswith("DRUG_") and u not in seen_dids:
                    seen_dids.add(u)
                    member_drugs.append((cid, u, data.get("evidence", [])))

        if not member_drugs and cls_info.get("entity_classes"):
            for ec in cls_info["entity_classes"]:
                for did in ent_by_class.get(ec, []):
                    if did in G and did not in seen_dids:
                        seen_dids.add(did)
                        ev_m = []
                        m_cls = cls_ids[0] if cls_ids else f"CLS_{cls_info['class_key']}"
                        for _, obj_c, edata in G.out_edges(did, data=True):
                            if edata.get("predicate") == "MEMBRE_DE":
                                ev_m = edata.get("evidence", [])
                                m_cls = obj_c
                                break
                        member_drugs.append((m_cls, did, ev_m))

        if member_drugs:
            d_names = [f"{did.split('_', 2)[-1]} (`{did}`)" for _, did, _ in member_drugs]
            rep_brands: list[str] = []
            brand_evs: list[dict] = []
            for _, did, _ in member_drugs:
                if did not in found_drugs:
                    found_drugs.append(did)
                for u_b, _, bdata in G.in_edges(did, data=True):
                    if bdata.get("predicate") == "CONTIENT" and u_b.startswith("BRAND_"):
                        lbl_b = str(G.nodes[u_b].get("label") or u_b)
                        if lbl_b not in rep_brands and len(rep_brands) < 8:
                            rep_brands.append(lbl_b)
                            brand_evs.extend((bdata.get("evidence") or [])[:1])
                        break

            first_cid, first_did, first_ev = member_drugs[0]
            all_evs = []
            for _, _, ev in member_drugs[:5]:
                all_evs.extend(ev[:1])
            all_evs.extend(brand_evs[:3])

            brands_txt = (
                f" Spécialités représentatives (MIPH) : {', '.join(rep_brands)}."
                if rep_brands
                else ""
            )
            findings.append(_make_finding(
                rule="traversee_classe_therapeutique",
                path=[first_cid, "MEMBRE_DE_INV", first_did],
                conclusion=(
                    f"Classe **{cls_label}** couverte dans Pharmeazor ({len(member_drugs)} DCI du catalogue) : "
                    f"{', '.join(d_names)}.{brands_txt}"
                ),
                niveau_ansm=None,
                evidence=all_evs or first_ev,
            ))

        seen_inter_keys: set[tuple[str, str]] = set()
        for cid in cls_ids:
            for u, v, data in list(G.out_edges(cid, data=True)) + list(G.in_edges(cid, data=True)):
                pred = data.get("predicate")
                other = v if u == cid else u
                if pred == "INTERAGIT_AVEC" and (cid, other) not in seen_inter_keys:
                    seen_inter_keys.add((cid, other))
                    if len(seen_inter_keys) <= 4:
                        findings.append(_make_finding(
                            rule="traversee_classe_therapeutique",
                            path=[cid, "INTERAGIT_AVEC", other],
                            conclusion=(
                                f"Interaction officielle de classe ({G.nodes[cid].get('label', cid)} <-> "
                                f"{G.nodes[other].get('label', other)}) — niveau ANSM : {data.get('niveau')}."
                            ),
                            niveau_ansm=data.get("niveau"),
                            evidence=data.get("evidence", []),
                        ))
                elif pred == "CONTRE_INDIQUE_DANS" and u == cid:
                    findings.append(_make_finding(
                        rule="traversee_classe_therapeutique",
                        path=[cid, "CONTRE_INDIQUE_DANS", v],
                        conclusion=(
                            f"Contre-indication de classe ({G.nodes[cid].get('label', cid)}) : "
                            f"{G.nodes[v].get('label', v)}."
                        ),
                        niveau_ansm=None,
                        evidence=data.get("evidence", []),
                    ))

    return findings, found_drugs


def _traverse_clinical_graph(G: nx.MultiDiGraph, drug_ids: list[str], query: str) -> list[dict]:
    """Collect TRAITE and CONTRE_INDIQUE_DANS graph paths for clinical queries."""
    targets, _ = detect_section_targets(query)
    q_lat = norm_latin(query)
    is_ci_phrase = bool(re.search(r"\bcontre\s+indiqu", q_lat))
    explicit_ind = any(w in q_lat.split() for w in ("indication", "indications", "traite", "traiter", "traitement", "uses", "treat"))
    want_ci = "contre" in targets or not targets
    want_ind = (("indications" in targets) and (not is_ci_phrase or explicit_ind)) or not targets

    ind_findings = []
    ci_findings = []

    for did in drug_ids:
        if did not in G:
            continue
        for _, obj, data in G.out_edges(did, data=True):
            pred = data.get("predicate")
            if pred == "TRAITE" and want_ind:
                ind_findings.append(_make_finding(
                    rule="traversee_graphe_indication",
                    path=[did, "TRAITE", obj],
                    conclusion=f"{did} est indiqué pour : {G.nodes[obj].get('label', obj)}.",
                    niveau_ansm=None,
                    evidence=data.get("evidence", []),
                ))
            elif pred == "CONTRE_INDIQUE_DANS" and want_ci:
                ci_findings.append(_make_finding(
                    rule="traversee_graphe_contre_indication",
                    path=[did, "CONTRE_INDIQUE_DANS", obj],
                    conclusion=f"{did} est contre-indiqué dans : {G.nodes[obj].get('label', obj)}.",
                    niveau_ansm=None,
                    evidence=data.get("evidence", []),
                ))
    return (ci_findings[:6] + ind_findings[:6])[:12]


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
    conflicts: list[dict] | None = None,
    tools_used: list[dict] | None = None,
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

    for cf in (conflicts or []):
        lines.append(f"- [Conflit / Version — {cf.get('type')}] {cf.get('details')}")

    for tl in (tools_used or []):
        if tl.get("status") == "unavailable":
            lines.append(f"- [Outil {tl.get('tool_name')} : indisponible] {tl.get('output', {}).get('detail', '')}")
        else:
            lines.append(f"- [Outil {tl.get('tool_name')} ({tl.get('status')})] {json.dumps(tl.get('output', {}), ensure_ascii=False)}")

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
    conflicts: list[dict] | None = None,
    tools_used: list[dict] | None = None,
) -> str:
    _load_dotenv()
    payload_ctx = {
        "symbolic_findings": findings[:12],
        "conflicts_resolved": conflicts or [],
        "tools_used": tools_used or [],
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
            for c in rag_chunks[:6]
        ],
        "safety_notice": SAFETY_NOTICE,
    }
    cache_payload_ctx = {
        **payload_ctx,
        "tools_used": [
            {k: v for k, v in t.items() if k != "latency_ms"} if isinstance(t, dict) else t
            for t in (tools_used or [])
        ],
    }
    cache_key = hashlib.sha256(
        json.dumps({"model": MODEL_NAME, "query": query.strip(), "ctx": cache_payload_ctx}, sort_keys=True).encode("utf-8")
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
    answer = ""
    last_err: Exception | None = None
    for attempt in range(5):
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
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            answer = data["choices"][0]["message"]["content"]
            break
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code == 429 and attempt < 4:
                retry_after = float(exc.headers.get("Retry-After", 0) or 0)
                wait_s = max(retry_after, (12, 25, 40, 60)[attempt])
                time.sleep(wait_s)
                continue
            raise
    else:
        raise RuntimeError(f"Échec Groq après retries : {last_err}")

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
    extra_chunks: list[dict] | None = None,
    include_trace: bool = True,
    fallback_on_error: bool = False,
) -> dict:
    """
    Main neuro-symbolic reasoning entrypoint (Semaines 4-5 - P5).
    Always returns the Week 5 shared JSON contract:
      - answer, status ("answered" | "no_conclusion" | "ambiguous" | "out_of_scope")
      - resolved_drugs, symbolic_findings, safety_notice
      - citations ([{chunk_id, source, tier, version_date, excerpt}])
      - conflicts ([{type, sources_compared, resolution_rule, winner}])
      - tools_used ([{tool_name, input, output, status, latency_ms}])
      - trace ({entities_resolved, documents_retrieved, graph_paths, rules_triggered, tools_used, steps})
    """
    ext_rules = _get_external_rules_module()
    steps: list[dict] = []
    pipeline_tools: list[dict] = []
    errors: list[dict] = []
    fallbacks: list[dict] = []

    # 0. Graph load step
    G: nx.MultiDiGraph | None = None
    graph_failed = False
    if graph is not None:
        G = graph
        steps.append({
            "step": "graph_load",
            "order": 1,
            "status": "success",
            "summary": f"Graphe fourni ({G.number_of_nodes()} noeuds, {G.number_of_edges()} arêtes)",
        })
        pipeline_tools.append({"tool": "graph_engine", "status": "success"})
    else:
        try:
            G = load_reasoning_graph()
            steps.append({
                "step": "graph_load",
                "order": 1,
                "status": "success",
                "summary": f"Graphe chargé ({G.number_of_nodes()} noeuds, {G.number_of_edges()} arêtes)",
            })
            pipeline_tools.append({"tool": "graph_engine", "status": "success"})
        except Exception as exc:
            if not fallback_on_error:
                raise
            graph_failed = True
            errors.append({"stage": "graph_load", "error_type": type(exc).__name__, "message": str(exc)})
            fallbacks.append({"stage": "graph_load", "fallback_mode": "empty_graph_rag_only", "reason": str(exc)})
            steps.append({
                "step": "graph_load",
                "order": 1,
                "status": "failed",
                "summary": f"Échec chargement graphe : {exc}",
            })
            pipeline_tools.append({"tool": "graph_engine", "status": "failed"})

    # 1. Entity resolution step
    parsed = _extract_mentions_and_ambiguities(query)
    mentions = parsed["mentions"]
    drug_ids = parsed["drug_ids"]
    ambiguous = parsed["ambiguous"]
    steps.append({
        "step": "entity_resolution",
        "order": 2,
        "status": "success",
        "summary": f"drug_ids={drug_ids}, ambiguous={bool(ambiguous)}",
    })
    pipeline_tools.append({"tool": "drug_resolver", "status": "success", "count": len(mentions)})

    # 1b. Explicit ambiguity handling (never guess silently)
    if ambiguous is not None:
        cands_str = ", ".join(c["dci"] for c in ambiguous.get("candidates", []))
        steps.append({"step": "scope_guardrail", "order": 3, "status": "success", "summary": f"Ambiguïté : {cands_str}"})
        answer = (
            f"{ambiguous.get('warning')} Candidats possibles : {cands_str}. "
            f"Veuillez préciser la molécule exacte.\n{SAFETY_NOTICE}"
        )
        res_out = {
            "query": query,
            "status": "ambiguous",
            "answer": answer,
            "resolved_drugs": [],
            "symbolic_findings": [],
            "citations": [],
            "conflicts": [],
            "tools_used": [],
            "safety_notice": SAFETY_NOTICE,
            "ambiguous_candidates": ambiguous.get("candidates", []),
        }
        if include_trace:
            res_out["trace"] = build_trace(
                mentions, [], [], [], steps,
                ambiguous=ambiguous,
                final_answer=answer,
                status="ambiguous",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={"pipeline": "reasoning_pipeline", "query": query, "empty_documents_expected": True, "empty_paths_expected": True},
            )
        return res_out

    q_lat = norm_latin(query)
    q_ar = norm_arabic(query)
    src_filter = detect_source_filter(query)
    _, is_clinical = detect_section_targets(query)
    resolved_classes = resolve_therapeutic_class(query) if not drug_ids else []
    in_cat_classes = [c for c in resolved_classes if c.get("in_catalogue")]
    out_cat_classes = [c for c in resolved_classes if not c.get("in_catalogue")]
    is_class_meta = bool(in_cat_classes) or src_filter == "ansm" or any(t in q_lat for t in CLASS_OR_META_TERMS)

    # 1c. Standalone greeting handling (instant, zero wasted LLM/RAG call)
    greet_lang = detect_greeting(query) if (not drug_ids and not resolved_classes) else None
    if greet_lang is not None:
        answer = build_greeting_response(greet_lang)
        steps.append({"step": "scope_guardrail", "order": 3, "status": "success", "summary": f"Salutation détectée ({greet_lang})"})
        res_out = {
            "query": query,
            "status": "answered",
            "intent": "greeting",
            "answer": answer,
            "resolved_drugs": [],
            "symbolic_findings": [],
            "citations": [],
            "conflicts": [],
            "tools_used": [],
            "safety_notice": SAFETY_NOTICE,
        }
        if include_trace:
            res_out["trace"] = build_trace(
                mentions, [], [], [], steps,
                final_answer=answer,
                status="answered",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={
                    "pipeline": "reasoning_pipeline",
                    "query": query,
                    "intent": "greeting",
                    "empty_entities_expected": True,
                    "empty_documents_expected": True,
                    "empty_paths_expected": True,
                },
            )
        return res_out

    # 2. Out-of-scope / missing clinical RCP / symptom / out-of-catalogue class guardrails
    if drug_ids and set(drug_ids).issubset(NO_CLINICAL_RCP_DRUGS):
        if is_clinical or any(w in q_lat for w in ("notice", "rcp", "posologie", "effets", "contre", "indications")):
            steps.append({"step": "scope_guardrail", "order": 3, "status": "success", "summary": "Aucun RCP clinique pour néfopam"})
            answer = (
                "Le néfopam ne dispose d'aucun RCP clinique (DailyMed, EMA ou ANPP) dans le corpus "
                f"Pharmeazor (couvert uniquement par la Nomenclature MIPH).\n{SAFETY_NOTICE}"
            )
            res_out = {
                "query": query,
                "status": "out_of_scope",
                "answer": answer,
                "resolved_drugs": drug_ids,
                "symbolic_findings": [],
                "citations": [],
                "conflicts": [],
                "tools_used": [],
                "safety_notice": SAFETY_NOTICE,
            }
            if include_trace:
                res_out["trace"] = build_trace(
                    mentions, [], [], [], steps,
                    final_answer=answer,
                    status="out_of_scope",
                    errors=errors,
                    fallbacks=fallbacks,
                    pipeline_tools=pipeline_tools,
                    metadata={"pipeline": "reasoning_pipeline", "query": query, "empty_documents_expected": True, "empty_paths_expected": True},
                )
            return res_out

    if not drug_ids and out_cat_classes and not in_cat_classes:
        cls_names = ", ".join(str(c["label"]) for c in out_cat_classes)
        steps.append({"step": "scope_guardrail", "order": 3, "status": "success", "summary": f"Classe hors catalogue : {cls_names}"})
        answer = (
            f"La classe **{cls_names}** ne figure pas dans le catalogue fermé des 40 médicaments de Pharmeazor "
            "(périmètre actuel : Antalgiques/AINS, Antibiotiques et Antihypertenseurs).\n"
            f"{SAFETY_NOTICE}"
        )
        res_out = {
            "query": query,
            "status": "out_of_scope",
            "answer": answer,
            "resolved_drugs": [],
            "symbolic_findings": [],
            "citations": [],
            "conflicts": [],
            "tools_used": [],
            "safety_notice": SAFETY_NOTICE,
        }
        if include_trace:
            res_out["trace"] = build_trace(
                mentions, [], [], [], steps,
                final_answer=answer,
                status="out_of_scope",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={"pipeline": "reasoning_pipeline", "query": query, "empty_documents_expected": True, "empty_paths_expected": True, "empty_entities_expected": True},
            )
        return res_out

    is_clinical_tool_q = bool(re.search(r"\b(cockcroft|gault|clairance\s+renale)\b", q_lat))
    if not drug_ids and not is_class_meta and not is_clinical_tool_q:
        symp = detect_symptom_intent(query)
        q_tokens = set(q_lat.split())
        is_supplement = any(
            (kw in q_lat if " " in kw else kw in q_tokens)
            for kw in SUPPLEMENT_KEYWORDS
        )
        steps.append({
            "step": "scope_guardrail",
            "order": 3,
            "status": "success",
            "summary": (
                f"Symptôme personnel ({symp['symptom_key']})"
                if symp
                else ("Complément alimentaire / vitamine hors catalogue" if is_supplement else "Aucune DCI du catalogue détectée")
            ),
        })
        if symp:
            answer = f"{build_symptom_refusal_response(symp)}\n{SAFETY_NOTICE}"
            intent_tag = f"symptom:{symp['symptom_key']}"
        elif is_supplement:
            answer = (
                "Les compléments alimentaires, vitamines et minéraux (ex. magnésium, vitamine D) "
                "ne sont pas couverts par le catalogue Pharmeazor (limité aux 40 médicaments essentiels : "
                "antalgiques/AINS, antibiotiques et antihypertenseurs). Aucune posologie ne peut être fournie ; "
                f"demandez conseil à votre pharmacien ou médecin.\n{SAFETY_NOTICE}"
            )
            intent_tag = "supplement_out_of_scope"
        else:
            answer = (
                "Aucun médicament du catalogue des 40 substances Pharmeazor n'a été reconnu dans cette "
                f"question. Impossible de conclure sans source du périmètre.\n{SAFETY_NOTICE}"
            )
            intent_tag = "out_of_scope"
        res_out = {
            "query": query,
            "status": "out_of_scope",
            "intent": intent_tag,
            "answer": answer,
            "resolved_drugs": [],
            "symbolic_findings": [],
            "citations": [],
            "conflicts": [],
            "tools_used": [],
            "safety_notice": SAFETY_NOTICE,
        }
        if include_trace:
            res_out["trace"] = build_trace(
                mentions, [], [], [], steps,
                final_answer=answer,
                status="out_of_scope",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={"pipeline": "reasoning_pipeline", "query": query, "empty_documents_expected": True, "empty_paths_expected": True, "empty_entities_expected": True},
            )
        return res_out

    if in_cat_classes and not mentions:
        for cinfo in in_cat_classes:
            mentions.append({
                "surface": str(cinfo.get("matched_term") or cinfo["class_key"]),
                "canonical_dci": str(cinfo["label"]),
                "canonical_id": str((cinfo.get("cls_ids") or [cinfo["class_key"]])[0]),
                "status": "exact" if float(cinfo.get("confidence", 0.0)) >= 0.99 else "fuzzy",
                "match_type": "therapeutic_class",
            })

    # 3. Hybrid RAG enrichment (expand class queries so typos like "anti falamatoire" retrieve ANSM/AINS chunks)
    is_version_q = any(w in q_lat for w in ("version", "versions", "conflit", "contradiction", "mise a jour", "compare", "comparer", "dailymed", "ema"))
    k_fetch = max(k, 10) if is_version_q else k
    rag_query = query
    if in_cat_classes and not drug_ids:
        cls_hints = " ".join(str(c["label"]) for c in in_cat_classes[:2])
        rag_query = f"{query} ({cls_hints})"
    rag_chunks: list[dict] = []
    raw_retrieval_count = 0
    retrieval_failed = False
    if is_clinical_tool_q and not drug_ids and not is_class_meta:
        steps.append({
            "step": "retrieval",
            "order": 3,
            "status": "skipped",
            "summary": "Calculateur clinique autonome sans DCI nommée (retrieval ignoré)",
        })
    else:
        try:
            rag_chunks = hybrid_search(rag_query, k=k_fetch)
            if is_version_q and rag_chunks:
                rag_chunks = rag_chunks + collect_alternate_version_chunks(rag_chunks)
            if extra_chunks:
                rag_chunks = list(extra_chunks) + rag_chunks
            raw_retrieval_count = len(rag_chunks)
            steps.append({
                "step": "retrieval",
                "order": 3,
                "status": "success",
                "summary": f"{len(rag_chunks)} extraits récupérés (extra_chunks={len(extra_chunks or [])})",
            })
            pipeline_tools.append({"tool": "hybrid_search_v2", "status": "success", "count": len(rag_chunks)})
        except Exception as exc:
            if not fallback_on_error:
                raise
            retrieval_failed = True
            errors.append({"stage": "retrieval", "error_type": type(exc).__name__, "message": str(exc)})
            fallbacks.append({"stage": "retrieval", "fallback_mode": "symbolic_graph_only", "reason": str(exc)})
            steps.append({
                "step": "retrieval",
                "order": 3,
                "status": "failed",
                "summary": f"Échec recherche hybride ({type(exc).__name__}): {exc}",
            })
            pipeline_tools.append({"tool": "hybrid_search_v2", "status": "failed"})

    # 4. Run symbolic rules & multi-hop graph traversals
    symbolic_findings: list[dict] = []
    is_interaction_q = (len(drug_ids) >= 2) or any(w in q_lat or w in q_ar for w in INTERACTION_KEYWORDS)

    if graph_failed or G is None:
        steps.append({
            "step": "graph_reasoning",
            "order": 4,
            "status": "skipped",
            "summary": "Raisonnement graphe ignoré (graph_load en échec)",
        })
        pipeline_tools.append({"tool": "symbolic_rules_adapter", "status": "skipped"})
    else:
        if ext_rules is not None and hasattr(ext_rules, "run_all_rules"):
            symbolic_findings.extend(ext_rules.run_all_rules(G, query, drug_ids))

        # Family 2: Doublon DCI
        symbolic_findings.extend(rule_doublon_dci(G, mentions, query=query))

        # Family 1 + multi-hop: Class inheritance & Brand -> DCI -> Interaction
        if len(drug_ids) >= 2:
            symbolic_findings.extend(rule_heritage_et_interaction(G, mentions, drug_ids))

        # Family 3: Class / Pregnancy
        if any(w in q_lat or w in q_ar for w in PREGNANCY_KEYWORDS):
            symbolic_findings.extend(rule_classe_grossesse(G, drug_ids, rag_chunks))

        # Family 4: Substitution / EQUIVALENT_DE
        if any(w in q_lat or w in q_ar for w in SUBSTITUTION_KEYWORDS):
            symbolic_findings.extend(rule_substitution_equivalent(G, mentions, drug_ids))

        # Direct Brand -> DCI resolution when user explicitly asks for the DCI
        is_dci_lookup = bool(
            re.search(r"\b(dci|principe\s+actif|substance\s+active|denomination\s+commune)\b", q_lat)
        )
        if len(drug_ids) == 1 and is_dci_lookup and not symbolic_findings:
            did = drug_ids[0]
            dci_label = str(G.nodes[did].get("label", did)) if did in G else did
            brand_mentions = [m for m in mentions if m.get("canonical_id") == did and m.get("match_type") == "brand"]
            b_nodes = _find_brand_nodes_for_mention(G, brand_mentions[0]["surface"], did) if brand_mentions else []
            evs = []
            if b_nodes and did in G and G.has_edge(b_nodes[0], did):
                for edge_data in G[b_nodes[0]][did].values():
                    if edge_data.get("predicate") == "CONTIENT" and edge_data.get("evidence"):
                        evs.extend(edge_data["evidence"][:1])
                        break
            if not evs and rag_chunks:
                top_c = rag_chunks[0]
                evs.append({
                    "chunk_id": top_c["chunk_id"],
                    "source": top_c.get("source_name", ""),
                    "tier": int(top_c.get("tier", 3)),
                    "version_date": str(top_c.get("version_date") or top_c.get("collected") or ""),
                    "citation": str(top_c.get("text", ""))[:260].strip(),
                })
            src_node = b_nodes[0] if b_nodes else (brand_mentions[0]["surface"] if brand_mentions else did)
            surf_lbl = brand_mentions[0]["surface"] if brand_mentions else dci_label
            symbolic_findings.append(_make_finding(
                rule="resolution_marque_dci",
                path=[src_node, "CONTIENT", did],
                conclusion=f"La spécialité '{surf_lbl}' correspond à la DCI officielle : {dci_label} ({did}).",
                niveau_ansm=None,
                evidence=evs,
            ))

        # General graph indications / contraindications when single drug clinical query
        if len(drug_ids) == 1 and not symbolic_findings:
            symbolic_findings.extend(_traverse_clinical_graph(G, drug_ids, query))

        # Therapeutic class exploration when a class was resolved without specific drugs
        if not drug_ids and in_cat_classes:
            cls_findings, cls_drugs = traverse_therapeutic_class(G, in_cat_classes)
            symbolic_findings.extend(cls_findings)
            if not drug_ids and cls_drugs:
                drug_ids = cls_drugs

        steps.append({
            "step": "graph_reasoning",
            "order": 4,
            "status": "success",
            "summary": f"{len(symbolic_findings)} conclusion(s) symbolique(s)",
        })
        pipeline_tools.append({"tool": "symbolic_rules_adapter", "status": "success", "count": len(symbolic_findings)})

    # 5. Clinical tools execution via P4 dynamic adapter
    tools_used = detect_and_run_clinical_tools(query, mentions, drug_ids)
    next_order = 5
    if tools_used:
        for t in tools_used:
            if t.get("status") == "offline_fallback":
                fallbacks.append({
                    "stage": "clinical_tools",
                    "fallback_mode": "local_corpus_only",
                    "reason": str((t.get("output") or {}).get("error") or "offline_fallback"),
                })

    # 6. Abstention check: interaction question between 2 drugs with 0 interaction findings
    if is_interaction_q and len(drug_ids) >= 2 and not graph_failed:
        has_interaction_or_dup = any(
            f["rule"] in ("traversee_interaction_directe", "regle_heritage_classe", "regle_doublon_dci")
            for f in symbolic_findings
        )
        if not has_interaction_or_dup:
            answer = _synthesize_deterministic(query, "no_conclusion", [], [], tools_used=tools_used)
            steps.append({"step": "abstention_check", "order": next_order, "status": "success", "summary": "Aucune interaction trouvée dans le graphe"})
            res_out = {
                "query": query,
                "status": "no_conclusion",
                "answer": answer,
                "resolved_drugs": drug_ids,
                "symbolic_findings": [],
                "citations": [],
                "conflicts": [],
                "tools_used": tools_used,
                "safety_notice": SAFETY_NOTICE,
            }
            if include_trace:
                res_out["trace"] = build_trace(
                    mentions, rag_chunks, [], tools_used, steps,
                    final_answer=answer,
                    status="no_conclusion",
                    errors=errors,
                    fallbacks=fallbacks,
                    pipeline_tools=pipeline_tools,
                    metadata={
                        "pipeline": "reasoning_pipeline",
                        "query": query,
                        "retrieval_raw_count": raw_retrieval_count,
                        "empty_paths_expected": True,
                        "empty_documents_expected": raw_retrieval_count == 0,
                    },
                )
            return res_out

    if not symbolic_findings and not rag_chunks and not tools_used:
        answer = _synthesize_deterministic(query, "no_conclusion", [], [], tools_used=tools_used)
        steps.append({"step": "abstention_check", "order": next_order, "status": "success", "summary": "Ni preuve graphe ni extrait RAG"})
        res_out = {
            "query": query,
            "status": "no_conclusion",
            "answer": answer,
            "resolved_drugs": drug_ids,
            "symbolic_findings": [],
            "citations": [],
            "conflicts": [],
            "tools_used": tools_used,
            "safety_notice": SAFETY_NOTICE,
        }
        if include_trace:
            res_out["trace"] = build_trace(
                mentions, [], [], tools_used, steps,
                final_answer=answer,
                status="no_conclusion",
                errors=errors,
                fallbacks=fallbacks,
                pipeline_tools=pipeline_tools,
                metadata={
                    "pipeline": "reasoning_pipeline",
                    "query": query,
                    "retrieval_raw_count": raw_retrieval_count,
                    "empty_paths_expected": True,
                    "empty_documents_expected": True,
                },
            )
        return res_out

    # 7. Citation verification & conflict/version resolution (P1 adapter)
    citations, conflicts, p1_mode = verify_citations_and_conflicts(
        symbolic_findings, rag_chunks, extra_chunks=extra_chunks, graph=G
    )

    status = "answered"
    if use_llm:
        try:
            answer = _synthesize_with_llm(
                query, symbolic_findings, rag_chunks, use_cache=use_cache,
                conflicts=conflicts, tools_used=tools_used,
            )
            steps.append({"step": "answer_synthesis", "order": next_order, "status": "success", "summary": f"Synthèse LLM ({MODEL_NAME})"})
            pipeline_tools.append({"tool": f"groq_llm:{MODEL_NAME}", "status": "success", "count": 1})
        except Exception as exc:
            if not fallback_on_error:
                raise
            errors.append({"stage": "answer_synthesis", "error_type": type(exc).__name__, "message": str(exc)})
            fallbacks.append({"stage": "answer_synthesis", "fallback_mode": "deterministic_synthesis", "reason": str(exc)})
            steps.append({"step": "answer_synthesis", "order": next_order, "status": "failed", "summary": f"Échec LLM ({type(exc).__name__}): {exc}"})
            pipeline_tools.append({"tool": f"groq_llm:{MODEL_NAME}", "status": "failed"})
            answer = _synthesize_deterministic(
                query, status, symbolic_findings, rag_chunks,
                conflicts=conflicts, tools_used=tools_used,
            )
            steps.append({"step": "deterministic_fallback", "order": next_order + 1, "status": "fallback", "summary": "Repli déterministe après échec LLM"})
            pipeline_tools.append({"tool": "deterministic_synthesizer", "status": "fallback", "count": 1})
    else:
        answer = _synthesize_deterministic(
            query, status, symbolic_findings, rag_chunks,
            conflicts=conflicts, tools_used=tools_used,
        )
        steps.append({"step": "answer_synthesis", "order": next_order, "status": "success", "summary": "Synthèse déterministe (use_llm=False)"})
        pipeline_tools.append({"tool": "deterministic_synthesizer", "status": "success", "count": 1})

    res_out = {
        "query": query,
        "status": status,
        "answer": answer,
        "resolved_drugs": drug_ids,
        "symbolic_findings": symbolic_findings,
        "citations": citations,
        "conflicts": conflicts,
        "tools_used": tools_used,
        "safety_notice": SAFETY_NOTICE,
    }
    if include_trace:
        n_paths = sum(1 for f in symbolic_findings if f.get("path"))
        res_out["trace"] = build_trace(
            mentions, rag_chunks, symbolic_findings, tools_used, steps,
            conflicts=conflicts,
            final_answer=answer,
            status=status,
            errors=errors,
            fallbacks=fallbacks,
            pipeline_tools=pipeline_tools,
            metadata={
                "pipeline": "reasoning_pipeline",
                "query": query,
                "retrieval_raw_count": raw_retrieval_count,
                "graph_paths_found": n_paths,
                "empty_paths_expected": n_paths == 0,
                "empty_documents_expected": raw_retrieval_count == 0 and not retrieval_failed,
                "is_class_meta": is_class_meta,
                "citations_mode": p1_mode,
            },
        )
    return res_out


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Pipeline de raisonnement neuro-symbolique Pharmeazor (Semaines 4-5)")
    ap.add_argument("--query", type=str, default=None, help="Question clinique à exécuter")
    ap.add_argument("--k", type=int, default=5, help="Nombre de documents RAG à récupérer")
    ap.add_argument("--show-trace", action="store_true", help="Afficher la trace complète d'exécution")
    ap.add_argument(
        "--trace-format",
        choices=["markdown", "json", "both"],
        default="markdown",
        help="Format d'affichage de la trace lorsque --show-trace est activé",
    )
    ap.add_argument(
        "--fallback-on-error",
        action="store_true",
        help="Activer le repli explicite en cas d'erreur retrieval, graphe ou LLM",
    )
    ap.add_argument("--no-llm", action="store_true", help="Mode déterministe sans appel Groq")
    ap.add_argument("--no-cache", action="store_true", help="Désactiver le cache disque LLM")
    ap.add_argument("--json", action="store_true", help="Sortie brute JSON complète du résultat")
    args = ap.parse_args(argv)

    if args.query:
        res = reason_and_answer(
            args.query,
            k=args.k,
            use_llm=not args.no_llm,
            use_cache=not args.no_cache,
            include_trace=True,
            fallback_on_error=args.fallback_on_error,
        )
        if args.json:
            print(json.dumps(res, ensure_ascii=False, indent=2))
        else:
            print("STATUS:", res["status"], "| DRUGS:", res["resolved_drugs"])
            print("\nREPONSE :\n", res["answer"])
            if args.show_trace:
                if args.trace_format in ("markdown", "both"):
                    print("\n" + format_trace_markdown(res))
                if args.trace_format in ("json", "both"):
                    print("\n" + format_trace_json(res))
    else:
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
            out = reason_and_answer(
                dq,
                k=args.k,
                use_llm=not args.no_llm,
                use_cache=not args.no_cache,
                include_trace=True,
                fallback_on_error=args.fallback_on_error,
            )
            print("STATUS:", out["status"], "| DRUGS:", out["resolved_drugs"])
            print("FINDINGS:", len(out["symbolic_findings"]), "| CITATIONS:", len(out["citations"]), "| CONFLICTS:", len(out["conflicts"]))
            print(out["answer"])
            if args.show_trace:
                if args.trace_format in ("markdown", "both"):
                    print("\n" + format_trace_markdown(out))
                if args.trace_format in ("json", "both"):
                    print("\n" + format_trace_json(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

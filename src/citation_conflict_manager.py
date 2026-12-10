"""
Pharmeazor — Semaine 5 — P1 : Citation & Conflict Manager

Compatible avec le format actuel de chunks.jsonl :
chunk_id, drug, text, source_name, tier, section, version_date, ...

Compatible aussi avec les triples :
subject, predicate, object, chunk_id, source, tier, version_date, citation, niveau.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any, Iterable, Optional


# ---------------------------------------------------------------------
# 1. Sources et hiérarchie par domaine
# ---------------------------------------------------------------------

SOURCE_ALIASES = {
    "ANPP": ("anpp", "rcp anpp", "notice anpp"),
    "MIPH": ("miph", "ministere", "ministère", "nomenclature"),
    "ANSM": ("ansm", "thesaurus", "thésaurus"),
    "EMA": ("ema",),
    "DAILYMED": ("dailymed", "daily med"),
    "OPENFDA": ("openfda", "open fda", "fda"),
    "PHARMNET": ("pharmnet", "pharm'net", "e-sahti", "esahti"),
    "MEDALGERIE": ("medalgerie", "medalgérie"),
    "DZAIR_PHARMA": ("dzair-pharma", "dzair pharma", "dzairpharma"),
}

DEFAULT_TIERS = {
    "ANPP": 1,
    "MIPH": 2,
    "ANSM": 3,
    "EMA": 3,
    "DAILYMED": 3,
    "OPENFDA": 3,
    "PHARMNET": 4,
    "MEDALGERIE": 4,
    "DZAIR_PHARMA": 4,
}

DOMAIN_AUTHORITY = {
    "interaction_severity": ("ANSM",),
    "nomenclature": ("MIPH", "ANPP"),
    "clinical": ("ANPP", "ANSM", "EMA", "DAILYMED", "OPENFDA"),
}

# Rang du plus grave au plus léger.
# Ces valeurs correspondent aux niveaux du graph_engine du projet.
LEVEL_RANK = {
    "contre_indication": 0,
    "association_deconseillee": 1,
    "precaution_emploi": 2,
    "a_prendre_en_compte": 3,
}


def normalize_text(value: Any) -> str:
    """Normalise accents, casse, apostrophes et espaces pour comparer des textes."""
    text = unicodedata.normalize("NFKC", str(value or ""))
    text = "".join(
        char for char in unicodedata.normalize("NFD", text)
        if unicodedata.category(char) != "Mn"
    )
    text = text.casefold().replace("’", "'").replace("‘", "'")
    return re.sub(r"\s+", " ", text).strip()


def canonical_source(name: Any) -> str:
    """Convertit les variantes d'un nom de source vers un nom canonique."""
    value = normalize_text(name)
    for canonical, aliases in SOURCE_ALIASES.items():
        if value == canonical.casefold():
            return canonical
        if any(value == normalize_text(alias) for alias in aliases):
            return canonical

    # Correspondance partielle utile lorsque le champ contient une URL.
    for canonical, aliases in SOURCE_ALIASES.items():
        if any(normalize_text(alias) in value for alias in aliases):
            return canonical

    return str(name or "UNKNOWN").strip().upper()


def source_tier(source: Any, declared_tier: Any = None) -> int:
    """Conserve le tier du chunk lorsqu'il existe, sinon utilise le référentiel."""
    try:
        if declared_tier is not None:
            return int(declared_tier)
    except (TypeError, ValueError):
        pass
    return DEFAULT_TIERS.get(canonical_source(source), 5)


def normalize_severity(value: Any) -> Optional[str]:
    """Accepte les niveaux du graph_engine et leurs variantes lisibles."""
    text = normalize_text(value).replace("-", "_").replace(" ", "_")
    if "contre" in text and "indi" in text:
        return "contre_indication"
    if "deconseill" in text:
        return "association_deconseillee"
    if "precaution" in text:
        return "precaution_emploi"
    if "prendre_en_compte" in text or text in ("apec", "a.p.e.c"):
        return "a_prendre_en_compte"
    return None


def parse_date(value: Any) -> date:
    """Accepte YYYY-MM-DD, YYYY-MM ou YYYY. Une date absente est la plus ancienne."""
    text = str(value or "").strip()
    for candidate in (text[:10], text[:7] + "-01", text[:4] + "-01-01"):
        try:
            return date.fromisoformat(candidate)
        except (ValueError, TypeError):
            continue
    return date.min


# ---------------------------------------------------------------------
# 2. Registre des chunks
# ---------------------------------------------------------------------

def _chunk_source(chunk: dict) -> Any:
    """Le corpus utilise source_name ; certains objets/triples utilisent source."""
    return chunk.get("source_name") or chunk.get("source")


def _chunk_drug(chunk: dict) -> Any:
    """Le corpus utilise drug ; certains formats peuvent utiliser dci."""
    return chunk.get("dci") or chunk.get("drug")


def _chunk_section(chunk: dict) -> Any:
    return chunk.get("section") or chunk.get("heading") or ""


class ChunkRegistry:
    """
    Indexe les chunks du JSONL et les mises à jour incrémentales.
    Le fichier chunks.jsonl original n'est jamais réécrit.
    """

    def __init__(
        self,
        chunks_path: Optional[str | Path] = None,
        graph_engine: Any = None,
        overlay_path: Optional[str | Path] = None,
    ):
        self.chunks: dict[str, dict] = {}
        self.graph_engine = graph_engine
        self.overlay_path = Path(overlay_path) if overlay_path else None

        if chunks_path and Path(chunks_path).exists():
            self.load_jsonl(chunks_path)

        # Le graph_engine du projet peut exposer un dictionnaire de chunks.
        graph_chunks = getattr(graph_engine, "chunks", None)
        if isinstance(graph_chunks, dict):
            for chunk_id, chunk in graph_chunks.items():
                if isinstance(chunk, dict):
                    item = dict(chunk)
                    item.setdefault("chunk_id", chunk_id)
                    self._index(item)

        if self.overlay_path and self.overlay_path.exists():
            self.load_jsonl(self.overlay_path)

    def _index(self, chunk: dict) -> None:
        chunk_id = chunk.get("chunk_id")
        if chunk_id:
            self.chunks[str(chunk_id)] = chunk

    def load_jsonl(self, path: str | Path) -> int:
        """Charge un fichier JSONL ; ignore les lignes JSON corrompues."""
        loaded = 0
        with open(path, encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(item, dict) and item.get("chunk_id"):
                    self._index(item)
                    loaded += 1
        return loaded

    def add_chunks(self, chunks: Iterable[dict]) -> None:
        for chunk in chunks:
            self._index(chunk)

    def get(self, chunk_id: Any) -> Optional[dict]:
        return self.chunks.get(str(chunk_id)) if chunk_id is not None else None

    def exists(self, chunk_id: Any) -> bool:
        return self.get(chunk_id) is not None

    def apply_update(self, new_chunk: dict) -> dict:
        """
        Ajoute un chunk à l'index et, si configuré, à l'overlay JSONL.
        Accepte les noms de champs réels du corpus (drug/source_name).
        """
        required = ("chunk_id", "text", "version_date")
        missing = [key for key in required if not new_chunk.get(key)]
        if not (_chunk_drug(new_chunk) and _chunk_source(new_chunk) and _chunk_section(new_chunk)):
            missing.append("drug/dci, source_name/source ou section")
        if missing:
            raise ValueError(f"Mise à jour refusée, champs manquants : {missing}")

        chunk_id = str(new_chunk["chunk_id"])
        if chunk_id in self.chunks:
            raise ValueError(f"chunk_id déjà présent : {chunk_id}")

        self._index(dict(new_chunk))

        if self.overlay_path:
            self.overlay_path.parent.mkdir(parents=True, exist_ok=True)
            with self.overlay_path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(new_chunk, ensure_ascii=False) + "\n")

        return new_chunk


# ---------------------------------------------------------------------
# 3. Validation des citations
# ---------------------------------------------------------------------

def validate_citations(triples: Iterable[dict], chunks: dict):
    """
    Fonction de compatibilité avec les premiers tests P1.
    Retourne (accepted, rejected).
    """
    accepted, rejected = [], []

    for triple in triples:
        chunk_id = triple.get("chunk_id")
        citation = triple.get("citation") or triple.get("excerpt")

        if not chunk_id or chunk_id not in chunks:
            rejected.append({"triple": triple, "reason": "chunk_id inexistant"})
            continue

        chunk = chunks[chunk_id]
        text = chunk.get("text", "")

        if not citation:
            rejected.append({"triple": triple, "reason": "citation vide"})
            continue

        if not text:
            rejected.append({"triple": triple, "reason": "texte du chunk indisponible"})
            continue

        if normalize_text(citation) not in normalize_text(text):
            rejected.append({"triple": triple, "reason": "citation absente du chunk"})
            continue

        # Vérifie aussi les métadonnées si elles sont fournies.
        chunk_source = _chunk_source(chunk)
        triple_source = triple.get("source")
        if triple_source and chunk_source:
            if canonical_source(triple_source) != canonical_source(chunk_source):
                rejected.append({"triple": triple, "reason": "source incohérente avec le chunk"})
                continue

        accepted.append(triple)

    return accepted, rejected


# ---------------------------------------------------------------------
# 4. Gestion des versions des triples (compatibilité avec les tests actuels)
# ---------------------------------------------------------------------

def manage_versions(triples: Iterable[dict]):
    """
    Classe les triples par (subject, source).
    Tous les triples à la date la plus récente restent current.
    """
    triples = list(triples)
    latest_dates = {}

    for triple in triples:
        subject = triple.get("subject")
        source = canonical_source(triple.get("source"))
        version = triple.get("version_date")

        if subject and source != "UNKNOWN" and version:
            key = (subject, source)
            parsed = parse_date(version)
            if key not in latest_dates or parsed > latest_dates[key]:
                latest_dates[key] = parsed

    current, obsolete, undated = [], [], []

    for triple in triples:
        item = dict(triple)
        subject = item.get("subject")
        source = canonical_source(item.get("source"))
        version = item.get("version_date")

        if not subject or source == "UNKNOWN" or not version:
            item["version_status"] = "unknown"
            undated.append(item)
            continue

        key = (subject, source)
        if parse_date(version) == latest_dates[key]:
            item["version_status"] = "current"
            current.append(item)
        else:
            item["version_status"] = "obsolete"
            obsolete.append(item)

    return current, obsolete, undated


# ---------------------------------------------------------------------
# 5. Rapport de citation et gestionnaire principal
# ---------------------------------------------------------------------

class CitationReport:
    def __init__(self):
        self.valid: list[dict] = []
        self.blocked: list[dict] = []
        self.warnings: list[dict] = []

    def to_dict(self) -> dict:
        return {
            "citations": self.valid,
            "blocked_citations": self.blocked,
            "warnings": self.warnings,
        }


class CitationConflictManager:
    def __init__(self, registry: ChunkRegistry):
        self.registry = registry

    @staticmethod
    def _version_key(chunk: dict) -> tuple:
        return (
            normalize_text(_chunk_drug(chunk)),
            canonical_source(_chunk_source(chunk)),
            normalize_text(_chunk_section(chunk)),
        )

    @staticmethod
    def _ref(item: dict) -> dict:
        source = _chunk_source(item) or item.get("source")
        return {
            "chunk_id": item.get("chunk_id"),
            "source": canonical_source(source),
            "tier": source_tier(source, item.get("tier")),
            "version_date": item.get("version_date"),
            "value": item.get("value"),
        }

    def latest_versions(self, chunks: Optional[Iterable[dict]] = None):
        """
        Retourne (chunks_actuels, versions_obsoletes).
        Conserve TOUS les chunks ayant la date la plus récente d'un même
        (DCI, source, rubrique), pas seulement un chunk.
        """
        pool = list(chunks) if chunks is not None else list(self.registry.chunks.values())
        groups: dict[tuple, list[dict]] = {}

        for chunk in pool:
            key = self._version_key(chunk)
            groups.setdefault(key, []).append(chunk)

        kept, obsolete = [], []
        for items in groups.values():
            latest_date = max(parse_date(item.get("version_date")) for item in items)
            for item in items:
                if parse_date(item.get("version_date")) == latest_date:
                    kept.append(item)
                else:
                    obsolete.append({
                        "chunk": item,
                        "type": "version_obsolete",
                        "replacement_candidates": [
                            self._ref(candidate)
                            for candidate in items
                            if parse_date(candidate.get("version_date")) == latest_date
                        ],
                    })

        return kept, obsolete

    def is_obsolete(self, chunk_id: str) -> Optional[dict]:
        chunk = self.registry.get(chunk_id)
        if not chunk:
            return None

        key = self._version_key(chunk)
        old_date = parse_date(chunk.get("version_date"))
        newer = [
            item for item in self.registry.chunks.values()
            if self._version_key(item) == key
            and parse_date(item.get("version_date")) > old_date
        ]
        return max(newer, key=lambda item: parse_date(item.get("version_date"))) if newer else None

    def validate_citations(self, citations: Iterable[dict]) -> CitationReport:
        report = CitationReport()

        for citation in citations or []:
            chunk_id = citation.get("chunk_id")
            excerpt = citation.get("excerpt") or citation.get("citation")

            if not chunk_id:
                report.blocked.append({"citation": citation, "reason": "chunk_id manquant"})
                continue

            chunk = self.registry.get(chunk_id)
            if chunk is None:
                report.blocked.append({
                    "citation": citation,
                    "reason": f"chunk_id inexistant : {chunk_id}",
                })
                continue

            text = chunk.get("text")
            if not excerpt:
                report.blocked.append({"citation": citation, "reason": "extrait vide"})
                continue
            if not text:
                report.blocked.append({"citation": citation, "reason": "texte du chunk indisponible"})
                continue
            if normalize_text(excerpt) not in normalize_text(text):
                report.blocked.append({"citation": citation, "reason": "extrait absent du chunk cité"})
                continue

            chunk_source = _chunk_source(chunk)
            given_source = citation.get("source")
            if given_source and chunk_source:
                if canonical_source(given_source) != canonical_source(chunk_source):
                    report.blocked.append({
                        "citation": citation,
                        "reason": "source incohérente avec le chunk",
                    })
                    continue

            # Les métadonnées affichées viennent du chunk, pas du LLM.
            report.valid.append({
                "chunk_id": str(chunk_id),
                "source": canonical_source(chunk_source),
                "tier": source_tier(chunk_source, chunk.get("tier")),
                "version_date": chunk.get("version_date"),
                "excerpt": excerpt,
            })

            newer = self.is_obsolete(str(chunk_id))
            if newer:
                report.warnings.append({
                    "chunk_id": str(chunk_id),
                    "type": "version_obsolete",
                    "message": (
                        f"Version {chunk.get('version_date')} remplacée par "
                        f"{newer.get('version_date')} ({newer.get('chunk_id')})"
                    ),
                    "newer_chunk_id": newer.get("chunk_id"),
                })

        return report

    # -----------------------------------------------------------------
    # 6. Résolution des conflits selon le domaine
    # -----------------------------------------------------------------

    @staticmethod
    def _claim_value(claim: dict) -> Any:
        return claim.get("value")

    @staticmethod
    def _normalized_claim_value(value: Any, domain: str) -> str:
        if domain == "interaction_severity":
            return normalize_severity(value) or normalize_text(value)
        return normalize_text(value)

    def resolve_conflict(
        self,
        claims: list[dict],
        domain: str,
        conflict_type: Optional[str] = None,
    ) -> Optional[dict]:
        """
        claims doivent décrire la même question/proposition.
        Format : {chunk_id, source, version_date, value, tier?}
        """
        if domain not in DOMAIN_AUTHORITY:
            raise ValueError(f"Domaine inconnu : {domain}")
        if not claims:
            return None

        # Ne garder que les versions les plus récentes par source.
        # En cas d'égalité de date, conserver toutes les affirmations :
        # elles peuvent révéler un conflit au sein de la même source.
        by_source: dict[str, list[dict]] = {}
        for claim in claims:
            source = canonical_source(claim.get("source"))
            by_source.setdefault(source, []).append(claim)

        latest_claims = []
        for source_claims in by_source.values():
            latest_date = max(parse_date(c.get("version_date")) for c in source_claims)
            latest_claims.extend(
                c for c in source_claims
                if parse_date(c.get("version_date")) == latest_date
            )

        normalized_values = {
            self._normalized_claim_value(self._claim_value(c), domain)
            for c in latest_claims
        }
        if len(normalized_values) <= 1:
            return None

        compared = [self._ref(c) for c in latest_claims]
        conflict = {
            "type": conflict_type or domain,
            "sources_compared": compared,
            "resolution_rule": "unresolved:no_authoritative_agreement",
            "winner": None,
       }

        if domain == "interaction_severity":
            observed_levels = [
                normalize_severity(c.get("value")) for c in latest_claims
             ]

            observed_levels = [
               level for level in observed_levels if level in LEVEL_RANK
             ]

            if observed_levels:
               most_severe = min(observed_levels, key=LEVEL_RANK.get)
               conflict["safety_note"] = (
                  f"Niveau le plus grave observé : "
                  f"{most_severe.replace('_', '-')}. "
                  "Ce niveau est signalé sans être déclaré gagnant."
              )

        # Appliquer l'autorité spécifique au domaine.
        for authority in DOMAIN_AUTHORITY[domain]:
            authoritative = [
                c for c in latest_claims
                if canonical_source(c.get("source")) == authority
            ]
            if not authoritative:
                continue

            authoritative_values = {
                self._normalized_claim_value(self._claim_value(c), domain)
                for c in authoritative
            }

            # Une source prioritaire qui se contredit elle-même ne permet
            # pas de fabriquer un gagnant.
            if len(authoritative_values) != 1:
                conflict["resolution_rule"] = (
                    f"unresolved:internal_disagreement:{authority}"
                )
                return conflict

            winner = authoritative[0]
            return {
                "type": conflict_type or domain,
                "sources_compared": compared,
                "resolution_rule": f"domain_authority:{domain}:{authority}",
                "winner": self._ref(winner),
            }

        # Aucune source autorisée du domaine n'est disponible.
        # Ne pas choisir automatiquement un tier inférieur comme gagnant.
        conflict["resolution_rule"] = f"unresolved:no_authority_source:{domain}"
        return conflict

    def process(
        self,
        citations: list[dict],
        claim_groups: Optional[list[dict]] = None,
    ) -> dict:
        """Point d'entrée destiné à l'intégration dans reasoning_pipeline.py."""
        report = self.validate_citations(citations)
        conflicts = []

        for group in claim_groups or []:
            result = self.resolve_conflict(
                group.get("claims", []),
                group["domain"],
                group.get("type"),
            )
            if result:
                conflicts.append(result)

        for warning in report.warnings:
            old_chunk = self.registry.get(warning["chunk_id"])
            new_chunk = self.registry.get(warning["newer_chunk_id"])
            if old_chunk and new_chunk:
                conflicts.append({
                    "type": "version_obsolete",
                    "sources_compared": [self._ref(old_chunk), self._ref(new_chunk)],
                    "resolution_rule": "latest_version_date",
                    "winner": self._ref(new_chunk),
                })

        output = report.to_dict()
        output["conflicts"] = conflicts
        output["status"] = "BLOCKED_CITATIONS" if report.blocked else "OK"
        return output


# ---------------------------------------------------------------------
# 7. Compatibilité avec le test initial resolve_interaction_conflict()
# ---------------------------------------------------------------------

def resolve_interaction_conflict(triples: Iterable[dict]) -> Optional[dict]:
    """
    Compatibilité avec les tests initiaux.
    Les triples fournis doivent déjà concerner le même couple de médicaments.
    """
    triples = list(triples)
    if not triples:
        return None

    # Si le prédicat est présent, ne retenir que les relations d'interaction.
    if any(t.get("predicate") for t in triples):
        triples = [
            t for t in triples
            if t.get("predicate") == "INTERAGIT_AVEC"
        ]
    if not triples:
        return None

    levels = [normalize_severity(t.get("niveau")) for t in triples]
    distinct_levels = {level for level in levels if level is not None}
    conflict_detected = len(distinct_levels) > 1

    ansm = [
        t for t in triples
        if canonical_source(t.get("source")) == "ANSM"
        and normalize_severity(t.get("niveau")) is not None
    ]

    if not ansm:
        return {
            "winner": None,
            "sources_compared": [t.get("source") for t in triples],
            "conflict_detected": conflict_detected,
            "resolution_rule": "No ANSM source available",
        }

    ansm_levels = {normalize_severity(t.get("niveau")) for t in ansm}
    if len(ansm_levels) > 1:
        return {
            "winner": None,
            "sources_compared": [t.get("source") for t in triples],
            "conflict_detected": True,
            "resolution_rule": "Unresolved - ANSM internal disagreement",
        }

    winner = ansm[0]
    return {
        "winner": winner,
        "sources_compared": [t.get("source") for t in triples],
        "conflict_detected": conflict_detected,
        "resolution_rule": "ANSM priority",
    }


# ---------------------------------------------------------------------
# 8. Simulation d'une mise à jour 2026 (overlay incrémental)
# ---------------------------------------------------------------------

def simulate_2026_update(
    manager: CitationConflictManager,
    old_chunk_id: str,
    new_text: str,
    version_date: str = "2026-11-15",
    new_chunk_id: Optional[str] = None,
) -> dict:
    """
    Ajoute une nouvelle version d'un chunk dans l'overlay.
    Ne reconstruit pas le graphe ni le fichier chunks.jsonl.
    """
    old = manager.registry.get(old_chunk_id)
    if old is None:
        raise KeyError(f"chunk_id introuvable : {old_chunk_id}")

    new_chunk = dict(old)
    new_chunk.update({
        "chunk_id": new_chunk_id or f"{old_chunk_id}__v{version_date}",
        "text": new_text,
        "version_date": version_date,
        "supersedes": old_chunk_id,
        "update_simulated": True,
    })

    before = len(manager.registry.chunks)
    manager.registry.apply_update(new_chunk)

    return {
        "old_chunk_id": old_chunk_id,
        "new_chunk_id": new_chunk["chunk_id"],
        "chunks_before": before,
        "chunks_after": len(manager.registry.chunks),
        "rebuild": False,
        "obsolete_detected": manager.is_obsolete(old_chunk_id) is not None,
    }


# ---------------------------------------------------------------------
# 9. Exécution CLI simple
# ---------------------------------------------------------------------

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Pharmeazor P1 — Citation & Conflict Manager"
    )
    parser.add_argument("--chunks", default="data/chunks.jsonl")
    parser.add_argument("--overlay", default="data/updates_2026.jsonl")
    parser.add_argument("--check", nargs="*", default=[])
    args = parser.parse_args()

    registry = ChunkRegistry(args.chunks, overlay_path=args.overlay)
    manager = CitationConflictManager(registry)

    print(f"{len(registry.chunks)} chunks chargés")
    current, obsolete = manager.latest_versions()
    print(f"{len(current)} chunks actuels")
    print(f"{len(obsolete)} chunks obsolètes")

    if args.check:
        citations = [{"chunk_id": chunk_id, "excerpt": ""} for chunk_id in args.check]
        print(json.dumps(
            manager.validate_citations(citations).to_dict(),
            ensure_ascii=False,
            indent=2,
        ))

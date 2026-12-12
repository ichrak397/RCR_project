"""
Tests P1 — Citation & Conflict Manager (Semaine 5)
8 cas de conflit/version, chacun avec son verdict attendu.
Les données sont fictives (valeurs « A », « B »...) : on teste la logique, pas la pharmacologie.
"""
import json
import tempfile
import unittest
from pathlib import Path

try:
    import pytest
except ImportError:  # Allow unittest discover when pytest is not installed
    pytest = None

from src.citation_conflict_manager import (
    ChunkRegistry, CitationConflictManager, simulate_2026_update,
)

CHUNKS = [
    {"chunk_id": "anpp_dciA_ci_2023", "dci": "dci_a", "source": "ANPP", "section": "contre-indications",
     "version_date": "2023-05-10", "text": "Ne pas utiliser en cas d'allergie connue à la substance active."},
    {"chunk_id": "anpp_dciA_poso_2024", "dci": "dci_a", "source": "ANPP", "section": "posologie",
     "version_date": "2024-02-01", "text": "Dose maximale : valeur A par jour."},
    {"chunk_id": "pharmnet_dciA_poso_2022", "dci": "dci_a", "source": "Pharm'Net", "section": "posologie",
     "version_date": "2022-09-01", "text": "Dose maximale : valeur B par jour."},
    {"chunk_id": "ansm_AxB_2025", "dci": "dci_a", "source": "ANSM", "section": "interactions",
     "version_date": "2025-01-15", "text": "DCI_A + DCI_B : association déconseillée."},
    {"chunk_id": "dzair_AxB_2021", "dci": "dci_a", "source": "dzair-pharma", "section": "interactions",
     "version_date": "2021-03-01", "text": "DCI_A + DCI_B : précaution d'emploi."},
]


def _make_mgr(base_dir: Path):
    path = base_dir / "chunks.jsonl"
    path.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in CHUNKS), encoding="utf-8")
    reg = ChunkRegistry(path, overlay_path=base_dir / "updates_2026.jsonl")
    return CitationConflictManager(reg)


if pytest is not None:
    @pytest.fixture
    def mgr(tmp_path):
        return _make_mgr(tmp_path)


# Cas 1 — citation valide : acceptée et enrichie depuis la base (tier, version_date)
def test_cas1_citation_valide(mgr):
    r = mgr.validate_citations([{"chunk_id": "anpp_dciA_poso_2024", "excerpt": "Dose maximale : valeur A"}])
    assert len(r.valid) == 1 and not r.blocked
    assert r.valid[0]["tier"] == 1 and r.valid[0]["version_date"] == "2024-02-01"


# Cas 2 — chunk_id inventé : BLOQUÉ
def test_cas2_chunk_id_invente_bloque(mgr):
    out = mgr.process([{"chunk_id": "anpp_dciA_poso_9999", "excerpt": "Dose maximale"}])
    assert out["citations"] == []
    assert out["status"] == "BLOCKED_CITATIONS"
    assert "inexistant" in out["blocked_citations"][0]["reason"]


# Cas 3 — chunk réel mais extrait falsifié ou source incohérente : BLOQUÉ
def test_cas3_extrait_ou_source_falsifies(mgr):
    r = mgr.validate_citations([
        {"chunk_id": "anpp_dciA_poso_2024", "excerpt": "Dose maximale : valeur Z"},
        {"chunk_id": "anpp_dciA_poso_2024", "source": "MEDAlgérie", "excerpt": "valeur A"},
    ])
    assert r.valid == []
    reasons = " | ".join(b["reason"] for b in r.blocked)
    assert "extrait absent" in reasons and "source incohérente" in reasons


# Cas 4 — sévérité d'interaction : ANSM l'emporte sur dzair-pharma
def test_cas4_severite_ansm_gagne(mgr):
    claims = [
        {"chunk_id": "ansm_AxB_2025", "source": "ANSM", "version_date": "2025-01-15", "value": "Association déconseillée"},
        {"chunk_id": "dzair_AxB_2021", "source": "dzair-pharma", "version_date": "2021-03-01", "value": "Précaution d'emploi"},
    ]
    c = mgr.resolve_conflict(claims, "interaction_severity")
    assert c["winner"]["source"] == "ANSM"
    assert c["resolution_rule"].startswith("domain_authority:interaction_severity:ANSM")
    assert len(c["sources_compared"]) == 2


# Cas 5 — posologie (clinique) : ANPP (officielle algérienne) l'emporte sur Pharm'Net
def test_cas5_clinique_anpp_gagne(mgr):
    claims = [
        {"chunk_id": "anpp_dciA_poso_2024", "source": "ANPP", "version_date": "2024-02-01", "value": "valeur A"},
        {"chunk_id": "pharmnet_dciA_poso_2022", "source": "Pharm'Net", "version_date": "2022-09-01", "value": "valeur B"},
    ]
    c = mgr.resolve_conflict(claims, "clinical", "dose_maximale")
    assert c["type"] == "dose_maximale"
    assert c["winner"]["chunk_id"] == "anpp_dciA_poso_2024"


# Cas 6 — nomenclature : MIPH l'emporte ; et valeurs identiques => aucun conflit
def test_cas6_nomenclature_miph_et_absence_de_conflit(mgr):
    claims = [
        {"chunk_id": "miph_1", "source": "Nomenclature officielle", "version_date": "2026-01-01", "value": "Comprimé 400 mg"},
        {"chunk_id": "dz_1", "source": "dzair-pharma", "version_date": "2025-06-01", "value": "Comprimé 200 mg"},
    ]
    assert mgr.resolve_conflict(claims, "nomenclature")["winner"]["source"] == "MIPH"
    same = [dict(claims[0]), dict(claims[1], value="comprimé  400 MG")]
    assert mgr.resolve_conflict(same, "nomenclature") is None


# Cas 7 — désaccord entre deux sources de même rang sans autorité : NON RÉSOLU, pas de gagnant
def test_cas7_conflit_non_resolu(mgr):
    claims = [
        {"chunk_id": "pn_1", "source": "Pharm'Net", "version_date": "2024-01-01", "value": "Contre-indication"},
        {"chunk_id": "ma_1", "source": "MEDAlgérie", "version_date": "2024-01-01", "value": "À prendre en compte"},
    ]
    c = mgr.resolve_conflict(claims, "interaction_severity")
    assert c["winner"] is None
    assert c["resolution_rule"].startswith("unresolved")
    assert "contre-indication" in c["safety_note"]  # on signale le plus grave, sans le déclarer gagnant


# Cas 8 — mise à jour 2026 d'une contre-indication sans reconstruction de la base
def test_cas8_mise_a_jour_2026_incrementale(mgr, tmp_path):
    summary = simulate_2026_update(
        mgr, "anpp_dciA_ci_2023",
        "Ne pas utiliser en cas d'allergie connue. Nouvelle contre-indication ajoutée en 2026 : situation X.",
        version_date="2026-11-15")
    assert summary["rebuild"] is False and summary["obsolete_detected"] is True
    assert summary["chunks_after"] == summary["chunks_before"] + 1
    # chunks.jsonl non modifié, la mise à jour est dans l'overlay
    assert len((tmp_path / "chunks.jsonl").read_text(encoding="utf-8").splitlines()) == len(CHUNKS)
    assert (tmp_path / "updates_2026.jsonl").exists()

    # citer l'ancienne version => acceptée mais signalée obsolète + conflit de version
    out = mgr.process([
        {
          "chunk_id": "anpp_dciA_ci_2023",
          "excerpt": "Ne pas utiliser en cas d'allergie connue"
        }
   ])
    assert out["warnings"][0]["newer_chunk_id"] == summary["new_chunk_id"]
    vc = [c for c in out["conflicts"] if c["type"] == "version_obsolete"]
    assert vc and vc[0]["winner"]["version_date"] == "2026-11-15"

    # latest_versions ne garde que la version 2026 pour cette rubrique
    kept, _ = mgr.latest_versions()
    ci = [k for k in kept if k["section"] == "contre-indications"]
    assert len(ci) == 1 and ci[0]["version_date"] == "2026-11-15"

    # rechargement : l'overlay est relu, la mise à jour persiste
    reg2 = ChunkRegistry(tmp_path / "chunks.jsonl", overlay_path=tmp_path / "updates_2026.jsonl")
    assert reg2.exists(summary["new_chunk_id"])


class TestCitationsConflictsP1(unittest.TestCase):
    """Runner unittest standard permettant d'exécuter les 8 cas P1 via `unittest discover`."""

    def test_cas1_citation_valide_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas1_citation_valide(_make_mgr(Path(tmp)))

    def test_cas2_chunk_id_invente_bloque_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas2_chunk_id_invente_bloque(_make_mgr(Path(tmp)))

    def test_cas3_extrait_ou_source_falsifies_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas3_extrait_ou_source_falsifies(_make_mgr(Path(tmp)))

    def test_cas4_severite_ansm_gagne_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas4_severite_ansm_gagne(_make_mgr(Path(tmp)))

    def test_cas5_clinique_anpp_gagne_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas5_clinique_anpp_gagne(_make_mgr(Path(tmp)))

    def test_cas6_nomenclature_miph_et_absence_de_conflit_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas6_nomenclature_miph_et_absence_de_conflit(_make_mgr(Path(tmp)))

    def test_cas7_conflit_non_resolu_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas7_conflit_non_resolu(_make_mgr(Path(tmp)))

    def test_cas8_mise_a_jour_2026_incrementale_unit(self):
        with tempfile.TemporaryDirectory() as tmp:
            test_cas8_mise_a_jour_2026_incrementale(_make_mgr(Path(tmp)), Path(tmp))
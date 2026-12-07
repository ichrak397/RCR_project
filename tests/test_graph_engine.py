import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import graph_engine as ge  # noqa: E402
import sample_data as sd  # noqa: E402


def write_jsonl(path, triples):
    with open(path, "w", encoding="utf-8") as f:
        for t in triples:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")


# ---------------- validation ----------------
def test_valid_triples_pass():
    for t in sd.valid_triples():
        assert ge.validate_triple(ge.canonicalize(t), sd.CHUNKS) == []


def test_each_invalid_triple_is_rejected():
    for reason, t in sd.invalid_triples().items():
        errs = ge.validate_triple(ge.canonicalize(t), sd.CHUNKS)
        assert errs, f"aurait du etre rejete : {reason}"


def test_load_rejects_bad_json_and_keeps_going(tmp_path):
    sd.write_sample(tmp_path)
    chunks = ge.load_chunks(tmp_path / "sample_chunks.jsonl")
    valid, rejected = ge.load_triples(tmp_path / "sample_triples.jsonl", chunks)
    assert len(valid) == len(sd.valid_triples())
    assert len(rejected) == len(sd.invalid_triples()) + 1  # + la ligne non-JSON
    assert any("JSON invalide" in r["errors"][0] for r in rejected)
    assert all(r["line"] > 0 and r["file"] for r in rejected)


# ---------------- canonicalisation ----------------
def test_symmetric_relations_are_canonical():
    t = sd.mk(sd.IBU, "INTERAGIT_AVEC", sd.ASA, "ansm_p01_b2", "x",
              niveau="precaution_emploi")
    c = ge.canonicalize(t)
    assert c["subject"] < c["object"]
    
# ---------------- deduplication ----------------
def test_dedup_merges_and_keeps_levels(tmp_path):
    write_jsonl(tmp_path / "t.jsonl", sd.valid_triples())
    valid, rejected = ge.load_triples(tmp_path / "t.jsonl", sd.CHUNKS)
    assert rejected == []
    facts, report = ge.dedupe_triples(valid)

    assert report["doublons_exacts"] == 1
    assert report["triplets_en_entree"] == 10

    # losartan hypertension : 2 sources -> 1 fait, 2 preuves
    hta = [f for f in facts if f["predicate"] == "TRAITE"]
    assert len(hta) == 1 and len(hta[0]["evidence"]) == 2
    assert hta[0]["evidence"][0]["tier"] <= hta[0]["evidence"][1]["tier"]

    # ibuprofene/ASA : 2 niveaux -> 2 faits distincts, jamais fusionnes
    inter = [f for f in facts if f["predicate"] == "INTERAGIT_AVEC"]
    assert sorted(f["niveau"] for f in inter) == ["association_deconseillee", "precaution_emploi"]

    # equivalents a l'envers : un seul fait, dans le sens canonique
    eq = [f for f in facts if f["predicate"] == "EQUIVALENT_DE"]
    assert len(eq) == 1 and eq[0]["subject"] < eq[0]["object"]


def test_dedup_is_idempotent(tmp_path):
    write_jsonl(tmp_path / "t.jsonl", sd.valid_triples())
    valid, _ = ge.load_triples(tmp_path / "t.jsonl", sd.CHUNKS)
    facts1, _ = ge.dedupe_triples(valid)
    facts2, _ = ge.dedupe_triples(valid + valid)  # tout en double
    assert len(facts1) == len(facts2)
    assert [len(f["evidence"]) for f in facts1] == [len(f["evidence"]) for f in facts2]


# ---------------- graphe ----------------
def build(tmp_path):
    write_jsonl(tmp_path / "t.jsonl", sd.valid_triples())
    valid, _ = ge.load_triples(tmp_path / "t.jsonl", sd.CHUNKS)
    facts, _ = ge.dedupe_triples(valid)
    return ge.build_graph(facts)


def test_build_graph_structure(tmp_path):
    G = build(tmp_path)
    assert G.nodes[sd.LOS]["type"] == "Substance"
    assert G.number_of_nodes() == 9
    assert G.number_of_edges() == 8
    # l'arc d'indication porte ses deux preuves
    edge = next(d for _, _, d in G.edges(data=True) if d["predicate"] == "TRAITE")
    assert edge["n_evidence"] == 2 and edge["sources"] == ["DailyMed", "EMA"]
    assert edge["best_tier"] == 3


def test_interaction_levels_both_directions_and_conflict(tmp_path):
    G = build(tmp_path)
    expected = ["association_deconseillee", "precaution_emploi"]

    assert ge.interaction_levels(G, sd.IBU, sd.ASA) == expected
    assert ge.interaction_levels(G, sd.ASA, sd.IBU) == expected

    assert len(G.graph["interaction_conflicts"]) == 1

    # Absence de relation = liste vide (jamais interpretee comme "sans risque")
    assert ge.interaction_levels(G, sd.LOS, sd.PARA) == []
def test_entities_enrich_nodes(tmp_path):
    write_jsonl(tmp_path / "t.jsonl", sd.valid_triples())
    valid, _ = ge.load_triples(tmp_path / "t.jsonl", sd.CHUNKS)
    facts, _ = ge.dedupe_triples(valid)
    ents = {
    sd.PARA: {
        "type": "Substance",
        "label": "paracetamol",
        "atc": "N02BE01"
         }
    }
    G = ge.build_graph(facts, ents)
    assert G.nodes[sd.PARA]["atc"] == "N02BE01"


# ---------------- export ----------------
def test_export_and_reload_roundtrip(tmp_path):
    G = build(tmp_path)
    paths = ge.export_graph(G, tmp_path / "out")
    for name in ("json", "graphml", "nodes", "edges", "stats"):
        assert paths[name].exists() and paths[name].stat().st_size > 0

    G2 = ge.load_graph(paths["json"])
    assert G2.number_of_nodes() == G.number_of_nodes()
    assert G2.number_of_edges() == G.number_of_edges()
    assert ge.interaction_levels(G2, sd.IBU, sd.ASA) == \
    ["association_deconseillee", "precaution_emploi"]
    # les preuves (citations) survivent a l'export
    edge = next(d for _, _, d in G2.edges(data=True) if d["predicate"] == "TRAITE")
    assert len(edge["evidence"]) == 2 and edge["evidence"][0]["citation"]


def test_full_pipeline_cli(tmp_path):
    sd.write_sample(tmp_path)
    r = ge.build_from_files(
        [tmp_path / "sample_triples.jsonl"],
        chunks_path=tmp_path / "sample_chunks.jsonl",
        out_dir=tmp_path / "out")
    assert r["stats"]["noeuds"] == 9
    assert len(r["rejected"]) == len(sd.invalid_triples()) + 1
    assert (tmp_path / "out" / "rejected_triples.jsonl").exists()

def test_dedupe_keeps_different_levels_with_same_evidence_id():
    t1 = sd.mk(sd.IBU, "INTERAGIT_AVEC", sd.ASA, "ansm_p01_b2", "x",
                niveau="association_deconseillee")
    t2 = sd.mk(sd.IBU, "INTERAGIT_AVEC", sd.ASA, "ansm_p01_b2", "x",
                niveau="precaution_emploi")

    t1 = ge.canonicalize(t1)
    t2 = ge.canonicalize(t2)

    t1["triple_id"] = ge.triple_id(
        t1["subject"], t1["predicate"], t1["object"],
        t1["chunk_id"], t1["citation"]
    )
    t2["triple_id"] = ge.triple_id(
        t2["subject"], t2["predicate"], t2["object"],
        t2["chunk_id"], t2["citation"]
    )

    facts, report = ge.dedupe_triples([t1, t2])

    assert len(facts) == 2
    assert {f["niveau"] for f in facts} == {
        "association_deconseillee",
        "precaution_emploi",
    }
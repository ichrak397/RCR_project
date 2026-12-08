"""
Phase A tests for provenance allowlist, manifest/HMAC reload verification,
dedup conflict preservation, graph exports, and Phase A triple validation.
"""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import validate_triples
from src import graph_engine
from src.ansm_review_policy import (
    TRUSTED_DIRECT_SOURCE_PATHS,
    applicability_scope_conflict,
    canonical_applicability_digest,
    is_trusted_direct_source_path,
)


class TestAnsmPhaseAProvenance(unittest.TestCase):
    def test_full_path_allowlist_rejects_arbitrary_same_basename(self):
        canonical = ROOT / "data" / "graph" / "triples_ansm_interactions.jsonl"
        self.assertIn(canonical.resolve(), TRUSTED_DIRECT_SOURCE_PATHS)
        self.assertTrue(is_trusted_direct_source_path(canonical))

        with tempfile.TemporaryDirectory() as td:
            spoof = Path(td) / "triples_ansm_interactions.jsonl"
            rec = {
                "subject": "CLS_a",
                "predicate": "INTERAGIT_AVEC",
                "object": "CLS_b",
                "chunk_id": "c1",
                "source": "ANSM",
                "tier": 3,
                "version_date": "2024-06-07",
                "citation": "cite1",
                "niveau": "a_prendre_en_compte",
                "origin_file": "triples_ansm_interactions.jsonl",
                "loaded_from": "triples_ansm_interactions.jsonl",
            }
            spoof.write_text(json.dumps(rec) + "\n", encoding="utf-8")
            self.assertFalse(is_trusted_direct_source_path(spoof))

            valid, rejected = graph_engine.load_triples([spoof], chunks=None)
            self.assertEqual(rejected, [])
            self.assertEqual(len(valid), 1)
            t = valid[0]
            self.assertEqual(t["loaded_from"], "triples_ansm_interactions.jsonl")
            self.assertEqual(t["origin_file"], "unverified")
            self.assertFalse(t["provenance_verified"])
            self.assertEqual(t["provenance_status"], "unverified")

    def test_trusted_allowlist_overwrites_spoofed_fields_and_hydrates_source_file(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            f1 = td / "triples_ansm_interactions.jsonl"
            f2 = td / "other_triples.jsonl"
            rec1 = {
                "subject": "CLS_a",
                "predicate": "INTERAGIT_AVEC",
                "object": "CLS_b",
                "chunk_id": "c1",
                "source": "SomeSource",
                "tier": 1,
                "version_date": "2024-01-01",
                "citation": "cite1",
                "niveau": "a_prendre_en_compte",
                "source_file": "thesaurus_ansm_2026.txt",
                "loaded_from": "wrong.jsonl",
                "origin_file": "wrong_origin.jsonl",
            }
            rec2 = {
                "subject": "CLS_c",
                "predicate": "INTERAGIT_AVEC",
                "object": "CLS_d",
                "chunk_id": "c2",
                "source": "OtherSource",
                "tier": 2,
                "version_date": "2024-01-02",
                "citation": "cite2",
                "niveau": "a_prendre_en_compte",
                "loaded_from": "also_wrong.jsonl",
            }
            f1.write_text(json.dumps(rec1, ensure_ascii=False) + "\n", encoding="utf-8")
            f2.write_text(json.dumps(rec2, ensure_ascii=False) + "\n", encoding="utf-8")

            chunks = {
                "c1": {"text": "cite1", "source_name": "SomeSource", "tier": 1, "version_date": "2024-01-01", "file": "ignored.txt"},
                "c2": {"text": "cite2", "source_name": "OtherSource", "tier": 2, "version_date": "2024-01-02", "file": "hydrated_origin.txt"},
            }
            valid, rejected = graph_engine.load_triples([f1, f2], chunks=chunks, trusted_source_paths=[f1, f2])
            self.assertEqual(len(rejected), 0, rejected)
            self.assertEqual(len(valid), 2)

            by_subj = {v["subject"]: v for v in valid}
            self.assertEqual(by_subj["CLS_a"]["source_file"], "thesaurus_ansm_2026.txt")
            self.assertEqual(by_subj["CLS_a"]["loaded_from"], "triples_ansm_interactions.jsonl")
            self.assertEqual(by_subj["CLS_a"]["origin_file"], "triples_ansm_interactions.jsonl")
            self.assertTrue(by_subj["CLS_a"]["provenance_verified"])

            self.assertEqual(by_subj["CLS_c"]["source_file"], "hydrated_origin.txt")
            self.assertEqual(by_subj["CLS_c"]["loaded_from"], "other_triples.jsonl")
            self.assertEqual(by_subj["CLS_c"]["origin_file"], "other_triples.jsonl")
            self.assertTrue(by_subj["CLS_c"]["provenance_verified"])

    def test_exported_triples_and_graph_require_out_of_band_proof(self):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            f1 = td / "triples_ansm_interactions.jsonl"
            rec = {
                "subject": "CLS_a",
                "predicate": "INTERAGIT_AVEC",
                "object": "CLS_b",
                "chunk_id": "c1",
                "source": "ANSM",
                "tier": 3,
                "version_date": "2024-06-07",
                "citation": "cite1",
                "niveau": "a_prendre_en_compte",
                "review_status": "approved_active",
                "approval_ref": "APR-1",
                "applicability": {"scope_kind": "class_with_exclusions", "exclusions": []},
            }
            f1.write_text(json.dumps(rec) + "\n", encoding="utf-8")
            valid, _ = graph_engine.load_triples([f1], trusted_source_paths=[f1])
            facts, _ = graph_engine.dedupe_triples(valid)
            G = graph_engine.build_graph(facts)

            out_dir = td / "out"
            paths = graph_engine.export_graph(G, out_dir, hmac_key="secret-hmac-key")
            self.assertTrue(paths["manifest"].exists())

            # Clean triples.jsonl check: unrelated blank fields omitted
            exported_row = json.loads(paths["triples"].read_text(encoding="utf-8").splitlines()[0])
            self.assertNotIn("scope_note_fr", exported_row)
            self.assertNotIn("legacy_review", exported_row)
            self.assertEqual(exported_row["origin_file"], "triples_ansm_interactions.jsonl")

            # Sibling export_manifest.json alone MUST NOT verify provenance
            reloaded_untrusted, _ = graph_engine.load_triples([paths["triples"]])
            self.assertFalse(reloaded_untrusted[0]["provenance_verified"])
            self.assertEqual(reloaded_untrusted[0]["loaded_from"], "triples.jsonl")
            self.assertEqual(reloaded_untrusted[0]["origin_file"], "unverified")

            g_untrusted = graph_engine.load_graph(paths["json"])
            ev_u = next(iter(g_untrusted.edges(data=True)))[2]["evidence"][0]
            self.assertFalse(ev_u["provenance_verified"])
            self.assertEqual(ev_u["origin_file"], "unverified")

            # Out-of-band digest verifies both triples.jsonl and graph.json
            m_digest = hashlib.sha256(paths["manifest"].read_bytes()).hexdigest()
            reloaded_digest, _ = graph_engine.load_triples([paths["triples"]], trusted_manifest_digest=m_digest)
            self.assertTrue(reloaded_digest[0]["provenance_verified"])
            self.assertEqual(reloaded_digest[0]["loaded_from"], "triples.jsonl")
            self.assertEqual(reloaded_digest[0]["origin_file"], "triples_ansm_interactions.jsonl")

            g_digest = graph_engine.load_graph(paths["json"], trusted_manifest_digest=m_digest)
            ev_d = next(iter(g_digest.edges(data=True)))[2]["evidence"][0]
            self.assertTrue(ev_d["provenance_verified"])
            self.assertEqual(ev_d["origin_file"], "triples_ansm_interactions.jsonl")

            # Out-of-band HMAC verifies; wrong HMAC fails closed
            reloaded_hmac, _ = graph_engine.load_triples([paths["triples"]], hmac_key="secret-hmac-key")
            self.assertTrue(reloaded_hmac[0]["provenance_verified"])
            reloaded_bad_hmac, _ = graph_engine.load_triples([paths["triples"]], hmac_key="wrong-key")
            self.assertFalse(reloaded_bad_hmac[0]["provenance_verified"])
            self.assertEqual(reloaded_bad_hmac[0]["origin_file"], "unverified")


class TestGatedScopeConflictAndValidation(unittest.TestCase):
    def test_dedupe_preserves_conflicting_same_triple_id_records(self):
        t1 = {
            "subject": "CLS_a",
            "predicate": "INTERAGIT_AVEC",
            "object": "CLS_b",
            "chunk_id": "c1",
            "source": "ANSM",
            "tier": 3,
            "version_date": "2024-06-07",
            "citation": "same cite",
            "niveau": "precaution_emploi",
            "population": "",
            "triple_id": "same_tid",
            "loaded_from": None,
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "review_status": "approved_active",
            "approval_ref": "APR-1",
            "applicability": {
                "scope_kind": "class_with_exclusions",
                "exclusions": [{"kind": "substance_reference_text", "label_fr": "lercanidipine"}],
            },
        }
        t2 = dict(t1)
        t2["applicability"] = {
            "scope_kind": "substance_reference_text",
            "substance_reference": {"label_fr": "lercanidipine"},
        }
        facts, report = graph_engine.dedupe_triples([t1, t2])
        self.assertEqual(report["doublons_exacts"], 0)
        self.assertEqual(report["gated_scope_conflicts"], 1)
        self.assertEqual(len(facts), 1)
        self.assertEqual(len(facts[0]["evidence"]), 2)
        self.assertTrue(facts[0]["_gated_ansm_applicability_conflict"])
        # Verify None normalized to ""
        self.assertEqual(facts[0]["evidence"][0]["loaded_from"], "")

    def test_canonical_applicability_digest_normalizes_order_and_case(self):
        app1 = {
            "scope_kind": "class_with_exclusions",
            "exclusions": [
                {"kind": "substance_reference_text", "label_fr": "Lercanidipine"},
                {"kind": "substance_reference_text", "label_fr": "  AMLODIPINE "},
            ],
            "monitoring": ["Kaliémie", "créatininémie"],
        }
        app2 = {
            "scope_kind": "class_with_exclusions",
            "exclusions": [
                {"kind": "substance_reference_text", "label_fr": "amlodipine"},
                {"kind": "substance_reference_text", "label_fr": "lercanidipine"},
            ],
            "monitoring": ["creatininemie", "kaliemie"],
        }
        self.assertEqual(canonical_applicability_digest(app1), canonical_applicability_digest(app2))
        conflict, _ = applicability_scope_conflict([
            {"loaded_from": "triples_ansm_interactions.jsonl", "applicability": app1},
            {"loaded_from": "triples_ansm_interactions.jsonl", "applicability": app2},
        ])
        self.assertFalse(conflict)

    def test_non_gated_does_not_cause_conflict(self):
        gated1 = {
            "loaded_from": "triples_ansm_interactions.jsonl",
            "origin_file": "triples_ansm_interactions.jsonl",
            "provenance_verified": True,
            "applicability": {
                "scope_kind": "substance_reference_text",
                "substance_reference": {"label_fr": "lercanidipine", "evidence_ref": {"chunk_id": "c1"}},
            },
        }
        non_gated = {
            "source": "DailyMed",
            "loaded_from": "triples_other.jsonl",
            "origin_file": "triples_other.jsonl",
            "provenance_verified": True,
            "applicability": {"scope_kind": "class_with_exclusions"},
        }
        conflict, _reason = applicability_scope_conflict([gated1, non_gated])
        self.assertFalse(conflict)

    def test_validation_rejects_approved_active_without_applicability_or_ref(self):
        base = {
            "subject": "CLS_a",
            "predicate": "INTERAGIT_AVEC",
            "object": "DRUG_01_paracetamol",
            "chunk_id": "c1",
            "source": "ANSM",
            "tier": 3,
            "version_date": "2024-06-07",
            "citation": "cite",
            "niveau": "precaution_emploi",
            "review_status": "approved_active",
        }
        errs = graph_engine.validate_triple(base, chunks=None)
        self.assertTrue(any("approval_ref" in e for e in errs))
        self.assertTrue(any("applicability" in e for e in errs))

        records = {
            "c1": {
                "chunk_id": "c1",
                "source_name": "ANSM",
                "version_date": "2024-06-07",
                "tier": 3,
                "section": "Interactions",
                "text": "cite",
            }
        }
        v_errs = validate_triples.validate_one(base, records, {"DRUG_01_paracetamol"}, {"CLS_a"})
        self.assertTrue(any("approval_ref" in e for e in v_errs))
        self.assertTrue(any("applicability" in e for e in v_errs))


if __name__ == "__main__":
    unittest.main()

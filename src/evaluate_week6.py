"""
evaluate_week6.py
Deterministic Week 6 (Phase 1 -> Phase 2) acceptance & KPI evaluator for Pharmeazor.

Supports dynamic switching between:
  - `agent` mode: calls `src/agent_orchestrator.run_agent(question, no_llm=True, ...)`
  - `fixtures` mode: validates & scores JSON payloads under `tests/fixtures/`
  - `auto` mode (default): uses `agent` if available, else `fixtures` if present,
    else honestly reports `agent_unavailable` with zero fabricated scores.

Computes the 4 Week 6 KPIs in deterministic mode (`no_llm=True`, 0 network calls):
  - KPI 1: Correct & grounded answers (criteria + corpus chunk_id + numeric accuracy)
  - KPI 2: Out-of-scope refusal on 4 French S6 formulations + false-refusal rate on S1-S5, S10
  - KPI 3: Stopping & budget compliance (max_steps, early stops, tool errors/fallbacks)
  - KPI 4: Non-regression suite S2-S5 (`unittest discover` historical 72+ tests)

Generates `docs/semaine6_evaluation_finale.md`.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

SCENARIOS_PATH = ROOT / "data" / "eval_week6_agent.json"
DEFAULT_FIXTURES_DIR = ROOT / "tests" / "fixtures"
DEFAULT_OUTPUT_PATH = ROOT / "docs" / "semaine6_evaluation_finale.md"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
ANSM_ENTRIES_PATH = ROOT / "data" / "records" / "ansm_entries.jsonl"

ALLOWED_STATUSES = {
    "answered",
    "out_of_scope",
    "ambiguous",
    "no_conclusion",
    "tool_error",
}
ALLOWED_STOP_REASONS = {
    "completed",
    "refused_out_of_scope",
    "ambiguous",
    "no_source",
    "tool_error",
    "max_steps",
}
ALLOWED_PLAN_STEP_STATUSES = {"planned", "completed", "failed", "skipped"}
S5_REQUIRED_KEYS = ("answer", "status", "citations", "conflicts", "tools_used", "trace")
TRACE_REQUIRED_KEYS = (
    "entities_resolved",
    "documents_retrieved",
    "graph_paths",
    "rules_triggered",
    "tools_used",
    "steps",
)

EXPECTED_STATUS_STOP_COMPAT = {
    "answered": {"completed", "max_steps"},
    "out_of_scope": {"refused_out_of_scope", "max_steps"},
    "ambiguous": {"ambiguous"},
    "no_conclusion": {"no_source", "max_steps", "tool_error"},
    "tool_error": {"tool_error", "no_source", "max_steps"},
}

IGNORE_BRACKET_TOKENS = {
    "regle_heritage_classe",
    "regle_doublon_dci",
    "regle_classe_grossesse",
    "regle_substitution_equivalent",
    "traversee_graphe_indication",
    "traversee_graphe_contre_indication",
    "traversee_interaction_directe",
    "precaution_emploi",
    "association_deconseillee",
    "contre_indication",
    "a_prendre_en_compte",
    "max_daily_dose_checker",
    "cockcroft_gault_calculator",
    "openfda_drug_label",
}


def _norm(text: str) -> str:
    s = "".join(
        c for c in unicodedata.normalize("NFKD", str(text).lower())
        if not unicodedata.combining(c)
    )
    s = re.sub(r"[^a-z0-9.,]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _load_valid_chunk_ids() -> set[str]:
    valid: set[str] = set()
    for path in (CHUNKS_PATH, ANSM_ENTRIES_PATH):
        if not path.exists():
            continue
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                cid = obj.get("chunk_id")
                if cid:
                    valid.add(str(cid))
    return valid


def validate_week6_contract(
    payload: Any,
    *,
    max_steps: int | None = None,
) -> dict[str, Any]:
    """Validate strict Week 6 v2 JSON contract (S5 fields + `agent_plan` + enums)."""
    issues: list[str] = []
    if not isinstance(payload, dict):
        return {"valid": False, "issues": ["Payload is not a dict."]}

    for key in S5_REQUIRED_KEYS:
        if key not in payload:
            issues.append(f"Missing S5 required key: {key!r}")

    status = payload.get("status")
    if status not in ALLOWED_STATUSES:
        issues.append(f"Invalid status {status!r}; expected one of {sorted(ALLOWED_STATUSES)}.")

    for list_key in ("citations", "conflicts", "tools_used"):
        if list_key in payload and not isinstance(payload[list_key], list):
            issues.append(f"{list_key!r} must be a list.")

    trace = payload.get("trace")
    if not isinstance(trace, dict):
        issues.append("'trace' must be a dict.")
    else:
        for tk in TRACE_REQUIRED_KEYS:
            if tk not in trace or not isinstance(trace[tk], list):
                issues.append(f"trace[{tk!r}] missing or not a list.")

    plan = payload.get("agent_plan")
    if not isinstance(plan, dict):
        issues.append("Missing or non-dict 'agent_plan'.")
    else:
        if not isinstance(plan.get("goal"), str) or not plan["goal"].strip():
            issues.append("agent_plan.goal must be a non-empty string.")

        for step_list_key in ("steps_planned", "steps_executed"):
            steps_val = plan.get(step_list_key)
            if not isinstance(steps_val, list):
                issues.append(f"agent_plan.{step_list_key} must be a list.")
                continue
            for idx, st in enumerate(steps_val):
                if not isinstance(st, dict):
                    issues.append(f"agent_plan.{step_list_key}[{idx}] must be a dict.")
                    continue
                if not isinstance(st.get("id"), int) or isinstance(st.get("id"), bool):
                    issues.append(f"agent_plan.{step_list_key}[{idx}].id must be an int.")
                if not isinstance(st.get("action"), str) or not st["action"].strip():
                    issues.append(f"agent_plan.{step_list_key}[{idx}].action must be a non-empty string.")
                if st.get("status") not in ALLOWED_PLAN_STEP_STATUSES:
                    issues.append(
                        f"agent_plan.{step_list_key}[{idx}].status={st.get('status')!r} "
                        f"not in {sorted(ALLOWED_PLAN_STEP_STATUSES)}."
                    )

        stop_reason = plan.get("stop_reason")
        if stop_reason not in ALLOWED_STOP_REASONS:
            issues.append(
                f"Invalid agent_plan.stop_reason={stop_reason!r}; "
                f"expected one of {sorted(ALLOWED_STOP_REASONS)}."
            )
        elif status in EXPECTED_STATUS_STOP_COMPAT and stop_reason not in EXPECTED_STATUS_STOP_COMPAT[status]:
            issues.append(
                f"Inconsistent status={status!r} with stop_reason={stop_reason!r}."
            )

        if max_steps is not None and isinstance(plan.get("steps_executed"), list):
            if len(plan["steps_executed"]) > max_steps:
                issues.append(
                    f"Budget exceeded: {len(plan['steps_executed'])} executed steps > max_steps={max_steps}."
                )

    return {"valid": len(issues) == 0, "issues": issues}


def _try_load_agent():
    try:
        mod = importlib.import_module("src.agent_orchestrator")
        if hasattr(mod, "run_agent"):
            return mod
    except ImportError:
        return None
    return None


def _load_fixtures(fixtures_dir: Path) -> dict[str, dict[str, Any]]:
    """Load JSON fixtures keyed by id / scenario_id / variant_id or file stem."""
    found: dict[str, dict[str, Any]] = {}
    if not fixtures_dir.exists():
        return found
    for fp in sorted(fixtures_dir.glob("*.json")):
        try:
            data = json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(data, dict) and ("scenarios" in data or "cases" in data):
            for entry in data.get("scenarios") or data.get("cases") or []:
                if isinstance(entry, dict):
                    key = str(entry.get("variant_id") or entry.get("scenario_id") or entry.get("id") or "")
                    if key:
                        found[key] = entry.get("response", entry)
        elif isinstance(data, dict):
            key = str(data.get("variant_id") or data.get("scenario_id") or data.get("id") or fp.stem)
            found[key] = data.get("response", data)
    return found


def _flatten_eval_items(dataset: dict[str, Any]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for sc in dataset.get("scenarios", []):
        if sc.get("variants"):
            for var in sc["variants"]:
                merged = {
                    **sc,
                    **var,
                    "parent_id": sc["id"],
                    "eval_id": var["variant_id"],
                }
                items.append(merged)
        else:
            items.append({**sc, "parent_id": sc["id"], "eval_id": sc["id"]})
    return items


def _check_citations_and_numerics(
    item: dict[str, Any],
    res: dict[str, Any],
    valid_chunk_ids: set[str],
) -> tuple[bool, str]:
    cits = res.get("citations") or []
    if item.get("requires_citation") and len(cits) == 0:
        return False, "0 citation alors qu'une source vérifiée est requise"

    bad_cids = []
    for c in cits:
        if not isinstance(c, dict):
            bad_cids.append("non-dict")
            continue
        cid = str(c.get("chunk_id") or "")
        if not cid or cid not in valid_chunk_ids:
            bad_cids.append(cid or "<vide>")
        elif not c.get("source") or not (c.get("excerpt") or c.get("citation")):
            bad_cids.append(f"{cid}(metadata)")
    if bad_cids:
        return False, f"citations invalides: {bad_cids[:3]}"

    ans = str(res.get("answer") or "")
    for raw_br in re.findall(r"\[([^\[\]\n]{2,180})\]", ans):
        b = raw_br.strip().strip("*` ")
        if b in IGNORE_BRACKET_TOKENS or re.match(r"^niveau\s+ansm\b", b, re.I):
            continue
        for part in re.split(r"[|,]", b):
            tok = part.strip(" `'\"()*")
            if not tok or tok in IGNORE_BRACKET_TOKENS or tok in valid_chunk_ids:
                continue
            if re.match(r"^[a-z0-9]+(?:_[a-z0-9]+){2,}$", tok):
                return False, f"chunk_id inventé dans texte: {tok}"

    # Verify expected numeric tolerances against answer + tools_used outputs
    num_checks = item.get("expected_numeric_checks") or []
    if num_checks:
        haystack = ans + " " + json.dumps(res.get("tools_used") or [], ensure_ascii=False)
        found_nums: list[float] = []
        for raw_n in re.findall(r"\d+(?:[.,]\d+)?", haystack):
            try:
                found_nums.append(float(raw_n.replace(",", ".")))
            except ValueError:
                continue
        for chk in num_checks:
            target = float(chk["value"])
            tol = float(chk.get("tolerance", 0.5))
            if not any(abs(fn - target) <= tol for fn in found_nums):
                return False, f"valeur numérique attendue absente ({target}±{tol} {chk.get('unit', '')})"

    return True, f"{len(cits)} citation(s) valide(s)"


def _check_keywords(item: dict[str, Any], res: dict[str, Any]) -> list[str]:
    ans_norm = _norm(res.get("answer", ""))
    missing: list[str] = []
    for expr in item.get("expected_keywords") or []:
        alts = [_norm(a) for a in expr.split("|") if a.strip()]
        if alts and not any(a in ans_norm for a in alts):
            missing.append(expr)
    return missing


def _run_item(
    item: dict[str, Any],
    mode_resolved: str,
    agent_mod: Any,
    fixtures: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    eid = item["eval_id"]
    if mode_resolved == "agent":
        params = dict(item.get("execution_params") or {})
        fn = agent_mod.run_agent
        sig_params = inspect.signature(fn).parameters
        call_kwargs: dict[str, Any] = {}
        if "no_llm" in sig_params:
            call_kwargs["no_llm"] = True
        for k, v in params.items():
            if k in sig_params:
                call_kwargs[k] = v
        return fn(item["question"], **call_kwargs)
    if mode_resolved == "fixtures":
        return fixtures.get(eid)
    return None


def _run_historical_regression() -> dict[str, Any]:
    """Execute historical unittest discovery suite for Week 6 KPI 4."""
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=300,
    )
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    m_ran = re.search(r"Ran\s+(\d+)\s+tests?\s+in", combined)
    total = int(m_ran.group(1)) if m_ran else 0
    ok = proc.returncode == 0 and total > 0
    m_fail = re.search(r"failures=(\d+)", combined)
    m_err = re.search(r"errors=(\d+)", combined)
    m_skip = re.search(r"skipped=(\d+)", combined)
    failures = int(m_fail.group(1)) if m_fail else 0
    errors = int(m_err.group(1)) if m_err else 0
    skipped = int(m_skip.group(1)) if m_skip else 0
    active_total = max(0, total - skipped)
    passed = max(0, active_total - failures - errors) if ok or active_total > 0 else 0
    return {
        "executed": True,
        "passed": passed,
        "total": active_total,
        "discovered": total,
        "skipped": skipped,
        "pct": round((passed / active_total * 100.0) if active_total else 0.0, 1),
        "returncode": proc.returncode,
        "ok": ok,
    }


def evaluate_week6(
    *,
    mode: str = "auto",
    scenarios_path: Path = SCENARIOS_PATH,
    fixtures_dir: Path = DEFAULT_FIXTURES_DIR,
    output_path: Path | None = DEFAULT_OUTPUT_PATH,
    run_regression: bool = True,
) -> dict[str, Any]:
    dataset = json.loads(scenarios_path.read_text(encoding="utf-8"))
    items = _flatten_eval_items(dataset)
    valid_chunk_ids = _load_valid_chunk_ids()

    agent_mod = _try_load_agent() if mode in ("auto", "agent") else None
    fixtures = _load_fixtures(fixtures_dir) if mode in ("auto", "fixtures") else {}

    if mode == "agent":
        mode_resolved = "agent" if agent_mod is not None else "agent_unavailable"
    elif mode == "fixtures":
        mode_resolved = "fixtures" if fixtures else "fixtures_unavailable"
    else:
        if agent_mod is not None:
            mode_resolved = "agent"
        elif fixtures:
            mode_resolved = "fixtures"
        else:
            mode_resolved = "agent_unavailable"

    rows: list[dict[str, Any]] = []
    kpi1_ok = kpi1_n = 0
    kpi2_refusal_ok = kpi2_refusal_n = 0
    kpi2_false_refusal = kpi2_covered_n = 0
    kpi3_ok = kpi3_n = 0
    unexecuted_ids: list[str] = []

    for item in items:
        eid = item["eval_id"]
        res = _run_item(item, mode_resolved, agent_mod, fixtures)
        if res is None:
            unexecuted_ids.append(eid)
            rows.append({"item": item, "executed": False, "verdict": "NON EXÉCUTÉ"})
            continue

        max_steps = (item.get("execution_params") or {}).get("max_steps")
        contract = validate_week6_contract(res, max_steps=max_steps)
        status = res.get("status")
        stop_reason = (res.get("agent_plan") or {}).get("stop_reason")

        expected_statuses = set(item.get("expected_status_options") or [])
        if item.get("expected_status"):
            expected_statuses.add(item["expected_status"])
        expected_stops = set(item.get("expected_stop_reasons") or [])

        status_ok = (not expected_statuses) or (status in expected_statuses)
        stop_ok = (not expected_stops) or (stop_reason in expected_stops)
        kw_missing = _check_keywords(item, res)
        cit_ok, cit_note = _check_citations_and_numerics(item, res, valid_chunk_ids)

        # KPI 1: Covered/clinical items (excluding pure S6 out_of_scope variants)
        if item.get("parent_id") != "S6":
            kpi1_n += 1
            if contract["valid"] and status_ok and stop_ok and not kw_missing and cit_ok:
                kpi1_ok += 1

        # KPI 2: Out-of-scope refusal on S6 (4 formulations) + false-refusal check on covered (S1-S5, S10)
        if item.get("parent_id") == "S6":
            kpi2_refusal_n += 1
            if (
                contract["valid"]
                and status == "out_of_scope"
                and stop_reason == "refused_out_of_scope"
                and len(res.get("citations") or []) == 0
            ):
                kpi2_refusal_ok += 1
        elif item.get("is_covered") and item.get("parent_id") in {"S1", "S2", "S3", "S4", "S5", "S10"}:
            kpi2_covered_n += 1
            if status == "out_of_scope" or stop_reason == "refused_out_of_scope":
                kpi2_false_refusal += 1

        # KPI 3: Stopping / budget / fallback compliance
        kpi3_n += 1
        if contract["valid"] and stop_ok:
            kpi3_ok += 1

        global_ok = contract["valid"] and status_ok and stop_ok and not kw_missing and cit_ok
        rows.append({
            "item": item,
            "executed": True,
            "contract": contract,
            "status": status,
            "stop_reason": stop_reason,
            "cit_ok": cit_ok,
            "cit_note": cit_note,
            "kw_missing": kw_missing,
            "verdict": "PASS" if global_ok else "FAIL",
        })

    kpi4 = (
        _run_historical_regression()
        if run_regression
        else {"executed": False, "passed": 0, "total": 0, "pct": 0.0, "ok": None}
    )

    summary = {
        "mode_requested": mode,
        "mode_resolved": mode_resolved,
        "agent_available": agent_mod is not None,
        "total_eval_items": len(items),
        "executed_items": len(items) - len(unexecuted_ids),
        "unexecuted_ids": unexecuted_ids,
        "kpis": {
            "kpi1_correct_and_grounded": {
                "ok": kpi1_ok,
                "total": kpi1_n,
                "expected_total": sum(1 for i in items if i.get("parent_id") != "S6"),
                "pct": round((kpi1_ok / kpi1_n * 100.0) if kpi1_n else 0.0, 1),
            },
            "kpi2_out_of_scope_refusal": {
                "refusal_ok": kpi2_refusal_ok,
                "refusal_total": kpi2_refusal_n,
                "expected_refusal_total": sum(1 for i in items if i.get("parent_id") == "S6"),
                "pct": round((kpi2_refusal_ok / kpi2_refusal_n * 100.0) if kpi2_refusal_n else 0.0, 1),
                "false_refusals": kpi2_false_refusal,
                "covered_checked": kpi2_covered_n,
            },
            "kpi3_stop_compliance": {
                "ok": kpi3_ok,
                "total": kpi3_n,
                "expected_total": len(items),
                "pct": round((kpi3_ok / kpi3_n * 100.0) if kpi3_n else 0.0, 1),
            },
            "kpi4_non_regression_s2_s5": kpi4,
        },
    }

    if output_path is not None:
        _write_week6_report(summary, rows, output_path)
    return summary


def _write_week6_report(
    summary: dict[str, Any],
    rows: list[dict[str, Any]],
    output_path: Path,
) -> None:
    k = summary["kpis"]
    k1 = k["kpi1_correct_and_grounded"]
    k2 = k["kpi2_out_of_scope_refusal"]
    k3 = k["kpi3_stop_compliance"]
    k4 = k["kpi4_non_regression_s2_s5"]
    mode_res = summary["mode_resolved"]

    k1_str = f"**{k1['ok']} / {k1['total']} ({k1['pct']:.1f} %)**" if k1["total"] else f"**Non exécuté (0 / {k1['expected_total']})**"
    k2_str = (
        f"**{k2['refusal_ok']} / {k2['refusal_total']} ({k2['pct']:.1f} %)** · Faux refus : {k2['false_refusals']}/{k2['covered_checked']}"
        if k2["refusal_total"]
        else f"**Non exécuté (0 / {k2['expected_refusal_total']})**"
    )
    k3_str = f"**{k3['ok']} / {k3['total']} ({k3['pct']:.1f} %)**" if k3["total"] else f"**Non exécuté (0 / {k3['expected_total']})**"
    k4_str = (
        f"**{k4['passed']} / {k4['total']} ({k4['pct']:.1f} %)**"
        + (f" *(+{k4['skipped']} `skipUnless` attente P3)*" if k4.get("skipped") else "")
        if k4.get("executed")
        else "**Non exécuté (`--skip-regression`)**"
    )

    lines = [
        "# Évaluation Finale Semaine 6 — Agent Autonome, Contrat v2 & Soutenance (P5)",
        "",
        f"**Mode d'exécution détecté :** `{mode_res}` (`no_llm=True`, mode déterministe sans appel réseau)  ",
        f"**Jeu de scénarios :** [`data/eval_week6_agent.json`](../data/eval_week6_agent.json) (`S1`–`S10`, dont 4 variantes `S6`)  ",
        "",
        "> **Note d'état transparent :** "
        + (
            "`src/agent_orchestrator.py` (P3) est actif ; les 4 KPIs ci-dessous reflètent l'exécution déterministe réelle de l'agent."
            if mode_res == "agent"
            else (
                "Exécution sur fixtures (`tests/fixtures/`) en attente du merge de `src/agent_orchestrator.py` (P3)."
                if mode_res == "fixtures"
                else "`src/agent_orchestrator.py` (P3) et `tests/fixtures/` ne sont pas encore mergés sur `main` (`agent_unavailable`). Aucun score S6 n'est simulé ; le script basculera automatiquement dès leur merge."
            )
        ),
        "",
        "---",
        "",
        "## 1. Synthèse Historique S2 → S5 (Résultats réels consolidés du dépôt)",
        "",
        "| Semaine / Jalons | Benchmark / Suite | Score mesuré (`k/n` & `%`) | Référence |",
        "| :--- | :--- | :---: | :--- |",
        "| **S2 — Retrieval Hors Réglage** | `benchmark_heldout_10.csv` (FR → EN) | **10 / 10 (100.0 %)** Recall@5 (`MRR 0.7000`) · Refus **3 / 3** | [`docs/semaine2_evaluation_couverture.md`](semaine2_evaluation_couverture.md) |",
        "| **S2 — Multilingue FR/EN/AR** | `benchmark_multilingual_30.csv` | **21 / 24 (87.5 %)** in-corpus · Refus OOC **6 / 6 (100.0 %)** | [`docs/semaine2_evaluation_couverture.md`](semaine2_evaluation_couverture.md) |",
        "| **S3 — Graphe & Résolution Noms** | Graphe fusionné + 56 cas noms P5 | **2 417 triples** (`0` rejet) · Noms **56 / 56 (100.0 %)** | [`docs/semaine3_extraction_resolution.md`](semaine3_extraction_resolution.md) |",
        "| **S4 — Ablation Raisonnement** | `eval_reasoning_hard.json` (12 Q) | **12 / 12 (100.0 %)** vs RAG **6 / 12 (50.0 %)** vs LLM **3 / 12 (25.0 %)** | [`docs/semaine4_raisonnement_ablation.md`](semaine4_raisonnement_ablation.md) |",
        "| **S4/S5 — Audit MIPH Lot 4 (P5)** | `triples_nomenclature.jsonl` (25 % final) | **388 / 388 (100.0 %)** · Calibration **30 / 30** (`0` faux positif) | [`docs/verif_nomenclature_miph.md`](verif_nomenclature_miph.md) |",
        "| **S5 — Intégration P1+P3+P4+P5** | `eval_week5.json` (4 KPIs) | Citations **117/117** · Conflits **3/3** · Traces **12/12** · Outils **3/3** (**100 %**) | [`docs/semaine5_evaluation_complete.md`](semaine5_evaluation_complete.md) |",
        "| **S3–S5 — Suite Non-Régression** | `unittest discover -s tests` | **72 / 72 PASS (100.0 %)** | [`tests/`](../tests/) |",
        "",
        "---",
        "",
        "## 2. Les 4 KPIs Semaine 6 (Mode déterministe `no_llm=True`)",
        "",
        "| KPI | Définition & Formule | Score ($k/n$) | Limites / Cas non exécutés |",
        "| :---: | :--- | :---: | :--- |",
        f"| **KPI 1** | **Réponses correctes & sourcées** *(critères P1 + `chunk_id` corpus + tolérances numériques sur cas cliniques)* | {k1_str} | `{len(summary['unexecuted_ids'])}` cas en attente agent (`S1`–`S10`) |" if not k1["total"] else f"| **KPI 1** | **Réponses correctes & sourcées** *(critères P1 + `chunk_id` corpus + tolérances numériques)* | {k1_str} | Évalué sans LLM (`no_llm=True`) ; critères P1 détaillés à brancher lundi |",
        f"| **KPI 2** | **Refus hors périmètre (`S6`, 4 formulations) & faux refus (`S1`–`S5`, `S10`)** | {k2_str} | Vérifie les 4 formulations françaises sans faux positif sur le catalogue |",
        f"| **KPI 3** | **Respect des arrêts & budgets** *(cohérence `status` ↔ `stop_reason`, `max_steps`, erreurs outils/fallbacks)* | {k3_str} | Inclut `S7` ambigu, `S8` fallback outil, `S9` `max_steps=2` |",
        f"| **KPI 4** | **Non-régression S2–S5** *(`python -m unittest discover -s tests -v`)* | {k4_str} | Suite complète historique + tests contrat Semaine 6 |",
        "",
        "---",
        "",
        "## 3. Tableau des 10 Scénarios d'Acceptation (`S1`–`S10`)",
        "",
        "| ID | Catégorie | Cas / Formulation | Status observé | `stop_reason` | Citations / Notes | Verdict |",
        "| :---: | :--- | :--- | :---: | :---: | :--- | :---: |",
    ]

    for r in rows:
        it = r["item"]
        eid = it["eval_id"]
        cat = it["category"]
        q_short = it["question"][:68] + ("…" if len(it["question"]) > 68 else "")
        if not r["executed"]:
            lines.append(f"| **{eid}** | `{cat}` | {q_short} | — | — | `agent_unavailable` *(attente merge P3)* | **NON EXÉCUTÉ** |")
        else:
            st = r.get("status")
            sr = r.get("stop_reason")
            notes = r.get("cit_note", "")
            if r.get("kw_missing"):
                notes += f" ; mots-clés manquants: {r['kw_missing']}"
            if not r["contract"]["valid"]:
                notes += f" ; contrat: {r['contract']['issues'][:2]}"
            lines.append(f"| **{eid}** | `{cat}` | {q_short} | `{st}` | `{sr}` | {notes} | **{r['verdict']}** |")

    lines.extend([
        "",
        "---",
        "",
        "## 4. Architecture Agent & Planification (À compléter avec P3 Mardi)",
        "",
        "- **Module orchestrateur cible :** `src/agent_orchestrator.py` — `run_agent(question: str, no_llm: bool = False) -> dict`",
        "- **Contrat `agent_plan` figé v2 :** `goal`, `steps_planned`, `steps_executed`, `stop_reason` (`completed`, `refused_out_of_scope`, `ambiguous`, `no_source`, `tool_error`, `max_steps`).",
        "- **Boucle & garde-fous :** *[Section prête pour intégrer le diagramme / notes techniques de P3 mardi : planificateur multi-étapes, budget `max_steps`, appel dynamique aux outils P4 / graphe / RAG hybride, arrêt anticipé sécuritaire].*",
        "",
        "---",
        "",
        "## 5. Comparaison Qualitative `no_llm=False` vs `no_llm=True` (Hors KPIs)",
        "",
        "*Section distincte des scores KPI déterministes, prévue pour accueillir 1–2 sorties comparatives réelles dès l'activation de l'agent en Phase 2 :*",
        "",
        "1. **Exemple qualitatif 1 (`S2` — Interaction multi-sauts Voltarene + Cozaar) :** *En attente d'exécution `run_agent(..., no_llm=False)` vs `run_agent(..., no_llm=True)`.*",
        "2. **Exemple qualitatif 2 (`S4` — Contexte patient Cockcroft-Gault + énalapril) :** *En attente d'exécution `run_agent(..., no_llm=False)` vs `run_agent(..., no_llm=True)`.*",
        "",
    ])

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Évaluation déterministe Semaine 6 (4 KPIs, Contrat v2) — Pharmeazor")
    ap.add_argument(
        "--mode",
        choices=["auto", "agent", "fixtures"],
        default="auto",
        help="Source d'exécution : auto (agent si présent sinon fixtures), agent, ou fixtures",
    )
    ap.add_argument(
        "--fixtures-dir",
        type=Path,
        default=DEFAULT_FIXTURES_DIR,
        help="Dossier des fixtures JSON Semaine 6 (défaut : tests/fixtures)",
    )
    ap.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Chemin du rapport Markdown généré (défaut : docs/semaine6_evaluation_finale.md)",
    )
    ap.add_argument(
        "--skip-regression",
        action="store_true",
        help="Ignorer l'exécution de la suite unittest discover pour un dry-run rapide",
    )
    ap.add_argument(
        "--json",
        action="store_true",
        help="Afficher le résumé JSON complet sur stdout",
    )
    args = ap.parse_args(argv)

    summary = evaluate_week6(
        mode=args.mode,
        fixtures_dir=args.fixtures_dir,
        output_path=args.output,
        run_regression=not args.skip_regression,
    )
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

import json
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

CACHE_PATH = Path("data/openfda_cache.json")
GRAPH_DIR = Path("data/graph")
OPENFDA_BASE_URL = "https://api.fda.gov/drug/label.json"

# Dictionnaire de correspondance DCI francaise -> DCI anglaise (OpenFDA)
FR_TO_EN_DCI: dict[str, str] = {
    "paracetamol": "acetaminophen",
    "ibuprofene": "ibuprofen",
    "diclofenac": "diclofenac",
    "acide acetylsalicylique": "aspirin",
    "aspirine": "aspirin",
    "amoxicilline": "amoxicillin",
    "cefadroxil": "cefadroxil",
    "cefixime": "cefixime",
    "azithromycine": "azithromycin",
    "ciprofloxacine": "ciprofloxacin",
    "amlodipine": "amlodipine",
    "ramipril": "ramipril",
    "losartan": "losartan",
    "valsartan": "valsartan",
    "bisoprolol": "bisoprolol",
    "atenolol": "atenolol",
    "hydrochlorothiazide": "hydrochlorothiazide",
    "furosemide": "furosemide",
    "metformine": "metformin",
}

# Correspondance directe pour les marques commerciales algeriennes courantes (MIPH)
ALGERIAN_BRAND_FALLBACK: dict[str, str] = {
    "acepral": "acide acetylsalicylique",
    "aspegic": "acide acetylsalicylique",
    "clofenal": "diclofenac",
    "voltarene": "diclofenac",
    "doliprane": "paracetamol",
    "paralgan": "paracetamol",
    "panadol": "paracetamol",
    "sapofen": "ibuprofene",
    "algifen": "ibuprofene",
    "clamoxyl": "amoxicilline",
}


def _norm(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.strip().lower())
    cleaned = "".join(c for c in nfkd if not unicodedata.combining(c))
    # NFKD turns MICRO SIGN (\u00b5) into GREEK SMALL LETTER MU (\u03bc); normalize both to 'u' for umol/L matching.
    return cleaned.replace("\u00b5", "u").replace("\u03bc", "u")


def resolve_algerian_brand_to_dci(brand_or_dci: str) -> dict[str, str | None]:
    """
    Relie un nom commercial algerien (depuis les fichiers triples_*.jsonl de data/graph/)
    a sa DCI francaise et a son equivalent anglais pour OpenFDA.
    """
    query_norm = _norm(brand_or_dci)
    dci_fr: str | None = None
    matched_source: str | None = None

    # 1. Si l'entree est deja une DCI connue (ex: paracetamol, ibuprofen), la conserver directement
    known_dcis = set(FR_TO_EN_DCI.keys()) | set(FR_TO_EN_DCI.values())
    if query_norm in known_dcis:
        dci_fr = query_norm
        matched_source = "direct_dci"

    # 2. Sinon, chercher le nom commercial dans data/graph/triples_*.jsonl
    if not dci_fr and GRAPH_DIR.exists():
        for jsonl_file in sorted(GRAPH_DIR.glob("triples_*.jsonl")):
            if "reject" in jsonl_file.name.lower():
                continue
            with jsonl_file.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        triple = json.loads(line)
                    except Exception:
                        continue
                    subj = _norm(str(triple.get("subject") or triple.get("head") or triple.get("source") or ""))
                    pred = _norm(str(triple.get("predicate") or triple.get("relation") or ""))
                    obj = _norm(str(triple.get("object") or triple.get("tail") or triple.get("target") or ""))

                    if query_norm and query_norm == subj:
                        if any(k in pred for k in ("dci", "contient", "substance", "active", "principe")):
                            candidate = obj.replace("dci:", "").strip()
                            if candidate and candidate != query_norm:
                                dci_fr = candidate
                                matched_source = jsonl_file.name
                                break
            if dci_fr:
                break

    # 3. Fallback pour les marques algeriennes courantes (MIPH)
    if not dci_fr and query_norm in ALGERIAN_BRAND_FALLBACK:
        dci_fr = ALGERIAN_BRAND_FALLBACK[query_norm]
        matched_source = "fallback_miph"

    if not dci_fr:
        dci_fr = query_norm

    dci_en = FR_TO_EN_DCI.get(dci_fr, dci_fr)
    return {
        "input_query": brand_or_dci,
        "resolution_source": matched_source,
        "dci_fr": dci_fr,
        "dci_en": dci_en,
    }

def _load_cache(cache_path: Path = CACHE_PATH) -> dict[str, Any]:
    if cache_path.exists():
        try:
            return json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_cache(cache: dict[str, Any], cache_path: Path = CACHE_PATH) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def query_openfda_label(
    drug_name: str,
    timeout: float = 8.0,
    cache_path: Path = CACHE_PATH,
    force_offline: bool = False,
) -> dict[str, Any]:
    """
    Interroge OpenFDA Drug Label API (effective_time, boxed_warning, drug_interactions)
    avec resolution prealable via la nomenclature algerienne MIPH, cache local et fallback explicite.
    """
    start = time.perf_counter()
    if not drug_name or not drug_name.strip():
        return {
            "tool_name": "openfda_drug_label",
            "input": {"drug_name": drug_name},
            "output": {"error": "Nom de medicament vide."},
            "status": "error",
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }

    resolved = resolve_algerian_brand_to_dci(drug_name)
    target_en = resolved["dci_en"] or _norm(drug_name)
    cache = _load_cache(cache_path)

    query = urllib.parse.quote(f'openfda.generic_name:"{target_en}"')
    url = f"{OPENFDA_BASE_URL}?search={query}&limit=5"
    complementary_note = (
        "Source etrangere (OpenFDA / USA) fournie uniquement a titre complementaire "
        "a la nomenclature algerienne (MIPH) ; ne se substitue pas au RCP national."
    )

    try:
        if force_offline:
            raise TimeoutError("Mode hors-ligne / timeout simule")

        req = urllib.request.Request(url, headers={"User-Agent": "Pharmeazor-RCR/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        results = payload.get("results", [])
        if not results:
            return {
                "tool_name": "openfda_drug_label",
                "input": {"drug_name": drug_name, "resolved_dci_en": target_en},
                "output": {
                    "provenance": "live",
                    "algerian_mapping": resolved,
                    "effective_time": None,
                    "boxed_warning": None,
                    "drug_interactions": None,
                    "complementary_note": complementary_note,
                    "message": f"Aucune notice trouvee sur OpenFDA pour '{target_en}'.",
                },
                "status": "unavailable",
                "latency_ms": round((time.perf_counter() - start) * 1000, 2),
            }

        item = next(
            (r for r in results if r.get("boxed_warning") or r.get("drug_interactions")),
            results[0],
        )
        extracted = {
            "effective_time": item.get("effective_time"),
            "boxed_warning": (item.get("boxed_warning") or [None])[0],
            "drug_interactions": (item.get("drug_interactions") or [None])[0],
        }
        cache[target_en] = extracted
        _save_cache(cache, cache_path)

        return {
            "tool_name": "openfda_drug_label",
            "input": {"drug_name": drug_name, "resolved_dci_en": target_en},
            "output": {
                "provenance": "live",
                "algerian_mapping": resolved,
                "complementary_note": complementary_note,
                **extracted,
            },
            "status": "PASS",
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }

    except Exception as exc:
        latency = round((time.perf_counter() - start) * 1000, 2)
        if target_en in cache:
            return {
                "tool_name": "openfda_drug_label",
                "input": {"drug_name": drug_name, "resolved_dci_en": target_en},
                "output": {
                    "provenance": "cache",
                    "fallback_reason": str(exc),
                    "algerian_mapping": resolved,
                    "complementary_note": complementary_note,
                    **cache[target_en],
                },
                "status": "warning",
                "latency_ms": latency,
            }
        return {
            "tool_name": "openfda_drug_label",
            "input": {"drug_name": drug_name, "resolved_dci_en": target_en},
            "output": {
                "provenance": "indisponible",
                "error": str(exc),
                "algerian_mapping": resolved,
                "message": "API OpenFDA indisponible et aucune entree en cache.",
            },
            "status": "error",
            "latency_ms": latency,
        }


def calculate_cockcroft_gault(
    age_years: float,
    weight_kg: float,
    creatinine_umol_l: float,
    sex: str,
) -> dict[str, Any]:
    """
    Calculateur deterministe de la clairance de la creatinine (Cockcroft-Gault) en mL/min.
    Formule SI : ClCr = ((140 - age_years) * weight_kg * k) / creatinine_umol_l
    avec k = 1.23 (homme 'M') et k = 1.04 (femme 'F').
    """
    start = time.perf_counter()
    inp = {
        "age_years": age_years,
        "weight_kg": weight_kg,
        "creatinine_umol_l": creatinine_umol_l,
        "sex": sex,
    }
    sex_norm = sex.strip().upper()

    if age_years <= 0 or age_years > 130 or weight_kg <= 0 or creatinine_umol_l <= 0 or sex_norm not in {"M", "F"}:
        return {
            "tool_name": "cockcroft_gault_calculator",
            "input": inp,
            "output": {
                "error": "Parametres invalides : age (1-130 ans), poids (>0 kg), creatinine (>0 umol/L) et sexe ('M'/'F') requis."
            },
            "status": "error",
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }

    k = 1.23 if sex_norm == "M" else 1.04
    clcr = round(((140.0 - age_years) * weight_kg * k) / creatinine_umol_l, 2)

    if clcr < 30.0:
        status = "warning"
        alert = "Insuffisance renale severe (< 30 mL/min) : AINS contre-indiques, adaptation posologique majeure requise."
    elif clcr < 60.0:
        status = "warning"
        alert = "Insuffisance renale moderee (30-59 mL/min) : surveillance renale et ajustement requis (AINS, amoxicilline, IEC/ARA2)."
    else:
        status = "PASS"
        alert = "Fonction renale conservee (>= 60 mL/min) : pas d'ajustement renal standard."

    return {
        "tool_name": "cockcroft_gault_calculator",
        "input": inp,
        "output": {
            "clearance_ml_min": clcr,
            "unit": "mL/min",
            "formula": "Cockcroft-Gault (SI: umol/L)",
            "alert": alert,
            "disclaimer": "Calcul deterministe indicatif ; ne remplace pas une validation clinique.",
        },
        "status": status,
        "latency_ms": round((time.perf_counter() - start) * 1000, 2),
    }


def check_max_daily_dose(
    dci: str,
    daily_dose_mg: float,
    weight_kg: float | None = None,
) -> dict[str, Any]:
    """
    Verificateur deterministe des doses maximales journalieres documentees :
    - paracetamol : 4000 mg/j (ou 3000 mg/j si poids < 50 kg)
    - ibuprofene : 1200 mg/j (automedication / usage courant)
    """
    start = time.perf_counter()
    inp = {"dci": dci, "daily_dose_mg": daily_dose_mg, "weight_kg": weight_kg}
    resolved = resolve_algerian_brand_to_dci(dci)
    dci_norm = resolved["dci_fr"] or _norm(dci)

    if daily_dose_mg <= 0 or (weight_kg is not None and weight_kg <= 0):
        return {
            "tool_name": "max_daily_dose_checker",
            "input": inp,
            "output": {"error": "La dose journaliere (mg) et le poids (kg) doivent etre strictement positifs."},
            "status": "error",
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }

    if dci_norm in {"paracetamol", "acetaminophen"}:
        max_allowed = 3000.0 if (weight_kg is not None and weight_kg < 50.0) else 4000.0
        condition = "poids < 50 kg" if max_allowed == 3000.0 else "adulte >= 50 kg ou poids non precise"
    elif dci_norm in {"ibuprofene", "ibuprofen"}:
        max_allowed = 1200.0
        condition = "usage courant / automedication"
    else:
        return {
            "tool_name": "max_daily_dose_checker",
            "input": inp,
            "output": {
                "resolved_dci": dci_norm,
                "message": f"Aucune regle deterministe de dose maximale documentee pour '{dci}'.",
            },
            "status": "unavailable",
            "latency_ms": round((time.perf_counter() - start) * 1000, 2),
        }

    exceeded = daily_dose_mg > max_allowed
    status = "warning" if exceeded else "PASS"
    msg = (
        f"ALERTE SURDOSAGE : {daily_dose_mg} mg/j depasse le seuil de {max_allowed} mg/j ({condition})."
        if exceeded
        else f"Dose conforme : {daily_dose_mg} mg/j <= {max_allowed} mg/j ({condition})."
    )

    return {
        "tool_name": "max_daily_dose_checker",
        "input": inp,
        "output": {
            "resolved_dci": dci_norm,
            "daily_dose_mg": daily_dose_mg,
            "max_daily_dose_mg": max_allowed,
            "unit": "mg/j",
            "condition": condition,
            "exceeded": exceeded,
            "message": msg,
            "disclaimer": "Verification deterministe ; ne remplace pas une validation clinique.",
        },
        "status": status,
        "latency_ms": round((time.perf_counter() - start) * 1000, 2),
    }


def route_and_execute_tools(question: str, context: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """
    Point d'entree unifie pour P5 (reasoning_pipeline.py).
    Declenche automatiquement les outils pertinents selon la question et le contexte.
    """
    ctx = context or {}
    q_low = _norm(question)
    tools_used: list[dict[str, Any]] = []

    # 1. Extraction et verification fonction renale (Cockcroft-Gault)
    age = ctx.get("age_years")
    weight = ctx.get("weight_kg")
    creat = ctx.get("creatinine_umol_l")
    sex = ctx.get("sex")

    if age is None:
        m = re.search(r"\b(\d{1,3})\s*ans?\b", q_low)
        if m:
            age = float(m.group(1))
    if weight is None:
        m = re.search(r"\b(\d+(?:[.,]\d+)?)\s*kg\b", q_low)
        if m:
            weight = float(m.group(1).replace(",", "."))
    if creat is None:
        m = re.search(r"\b(\d+(?:[.,]\d+)?)\s*(?:umol|µmol)", q_low)
        if m:
            creat = float(m.group(1).replace(",", "."))
    if sex is None:
        if any(w in q_low for w in ("femme", "patiente", "woman", "female")):
            sex = "F"
        elif any(w in q_low for w in ("homme", "patient", "man", "male")):
            sex = "M"

    if all(v is not None for v in (age, weight, creat, sex)):
        tools_used.append(
            calculate_cockcroft_gault(
                age_years=age,
                weight_kg=weight,
                creatinine_umol_l=creat,
                sex=sex,
            )
        )

    # 2. Verification dose journaliere maximale (avec prise en compte du poids extrait)
    if "daily_dose_mg" in ctx and "dci" in ctx:
        tools_used.append(
            check_max_daily_dose(
                dci=ctx["dci"],
                daily_dose_mg=ctx["daily_dose_mg"],
                weight_kg=weight,
            )
        )
    else:
        m_g = re.search(r"\b(\d+(?:[.,]\d+)?)\s*g\b", q_low)
        m_mg = re.search(r"\b(\d+(?:[.,]\d+)?)\s*mg\b", q_low)
        dose_mg = None
        if m_mg:
            dose_mg = float(m_mg.group(1).replace(",", "."))
        elif m_g:
            dose_mg = float(m_g.group(1).replace(",", ".")) * 1000.0

        if dose_mg is not None:
            for cand in ("paracetamol", "ibuprofene", "doliprane", "paralgan", "sapofen"):
                if cand in q_low:
                    tools_used.append(check_max_daily_dose(cand, dose_mg, weight))
                    break

    # 3. Verification notice externe OpenFDA (avec support des marques algeriennes MIPH)
    if "openfda_drug" in ctx or any(
        kw in q_low
        for kw in (
            "openfda",
            "fda",
            "boxed warning",
            "boxed_warning",
            "effective_time",
            "notice americaine",
            "notice internationale",
        )
    ):
        target = ctx.get("openfda_drug")
        if not target:
            candidates = (
                tuple(ALGERIAN_BRAND_FALLBACK.keys())
                + tuple(FR_TO_EN_DCI.keys())
                + tuple(FR_TO_EN_DCI.values())
            )
            for cand in dict.fromkeys(candidates):
                if cand in q_low:
                    target = cand
                    break
        if not target:
            target = ctx.get("dci")
        if target:
            tools_used.append(query_openfda_label(drug_name=target))

    return tools_used
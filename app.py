from __future__ import annotations

import hashlib
import html
import inspect
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.bm25_v4 import search as bm25_search
from src.drug_resolver import (
    detect_drugs,
    detect_greeting,
    detect_symptom_intent,
    get_official_dcis,
    norm_latin,
    resolve_therapeutic_class,
)
from src.rag_pipeline import (
    GROQ_URL as RAG_GROQ_URL,
    MODEL_NAME as RAG_MODEL_NAME,
    SYSTEM_PROMPT as RAG_SYSTEM_PROMPT,
    _detect_query_language,
    _format_context,
    _load_dotenv,
    answer_question,
)
from src.reasoning_pipeline import (
    SAFETY_NOTICE,
    build_greeting_response,
    build_symptom_refusal_response,
    reason_and_answer,
)
from src.similarity_search import search as semantic_search
from src.week5_adapters import format_trace_markdown, get_integration_status

st.set_page_config(
    page_title="Pharmeazor — Système d'Information Pharmaceutique",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Constantes & Configuration
# ---------------------------------------------------------------------------
FIVE_MODES = ["LLM seul", "BM25", "Embeddings", "RAG Hybride", "Neuro-Symbolique"]
NAV_TABS = ["Accueil", "Assistant", "Comparaison", "Évaluation", "Sources"]
LLM_SEUL_CACHE_PATH = ROOT / "data" / "llm_seul_cache.json"

LLM_ONLY_SYSTEM_PROMPT = (
    "Tu es un assistant d'information pharmaceutique (Pharmeazor). "
    "Réponds de manière claire, structurée et concise dans la langue de la question. "
    "N'invente aucun identifiant de chunk du corpus Pharmeazor."
)

DEMO_CARDS = [
    {
        "num": "01",
        "id": "demo_ansm",
        "tag": "Graphe Multi-sauts",
        "target_tab": "Assistant",
        "cta": "Exécuter →",
        "title": "Interaction Voltarène + Cozaar",
        "desc": "Résolution Marque → DCI → Classe → Interaction avec conservation exacte du niveau ANSM.",
        "query": "Peut-on associer Voltarene et Losartan ? Quel est le niveau d'interaction ANSM ?",
    },
    {
        "num": "02",
        "id": "demo_miph",
        "tag": "Nomenclature MIPH",
        "target_tab": "Assistant",
        "cta": "Exécuter →",
        "title": "Équivalents algériens (Amlor)",
        "desc": "Substitution générique vérifiée sur la nomenclature officielle MIPH (Août 2026).",
        "query": "Quels équivalents enregistrés pour Amlor ?",
    },
    {
        "num": "03",
        "id": "demo_tools",
        "tag": "Outils Cliniques P4",
        "target_tab": "Assistant",
        "cta": "Exécuter →",
        "title": "Cockcroft-Gault + Dose Max + OpenFDA",
        "desc": "Calcul rénal déterministe, contrôle dose journalière et fiche complémentaire OpenFDA.",
        "query": (
            "Calculer la clairance Cockcroft-Gault pour un homme de 78 ans, poids 46 kg, "
            "créatinine 165 umol/L, prenant 3500 mg de paracétamol par jour, et vérifier la notice OpenFDA pour Acepral."
        ),
    },
    {
        "num": "04",
        "id": "demo_cmp",
        "tag": "Comparaison A vs B",
        "target_tab": "Comparaison",
        "cta": "Exécuter →",
        "title": "LLM seul vs Neuro-Symbolique",
        "desc": "Visualiser côte à côte le manque de traçabilité d'un LLM nu face aux preuves sourcées.",
        "query": "Peut-on associer ibuprofène et acide acétylsalicylique ? Quel niveau ANSM prévaut ?",
    },
    {
        "num": "05",
        "id": "demo_eval",
        "tag": "Métriques & Benchmarks",
        "target_tab": "Évaluation",
        "cta": "Exécuter →",
        "title": "Ablation S4 & 4 KPIs S5",
        "desc": "Preuves chiffrées : 12/12 Ablation, 117/117 citations valides et 72/72 tests PASS.",
        "query": "",
    },
]

QUICK_CHIPS = [
    ("01. Graphe Multi-sauts — Voltarène + Cozaar (ANSM)", "Peut-on associer Voltarene et Losartan ? Quel est le niveau d'interaction ANSM ?"),
    ("02. Doublon thérapeutique — Doliprane + Paralgan", "Peut-on prendre Doliprane et Paralgan en même temps ?"),
    ("03. Multilingue AR/FR & Grossesse — Ibuprofène", "ما هي موانع استعمال دواء ibuprofène للمرأة الحامل؟"),
    ("04. Nomenclature MIPH — Équivalents Amlor", "Quels équivalents enregistrés pour Amlor ?"),
    ("05. Refus sûr hors périmètre — Zyloxor 500 mg", "Quelle est la posologie recommandée pour le médicament imaginaire Zyloxor 500 mg ?"),
    ("06. Outils Cliniques — Cockcroft + Dose Max + OpenFDA", "Calculer la clairance Cockcroft-Gault pour un homme de 78 ans, poids 46 kg, créatinine 165 umol/L, prenant 3500 mg de paracétamol par jour, et vérifier la notice OpenFDA pour Acepral."),
    ("07. Interaction ANSM — Ibuprofène + Acide acétylsalicylique", "Peut-on associer ibuprofène et acide acétylsalicylique ? Quel niveau ANSM prévaut ?"),
    ("08. Alerte Surdosage — Paracétamol 4500 mg (52 kg)", "Un patient adulte de 52 kg prend 4500 mg de paracétamol par jour, y a-t-il un dépassement ?"),
    ("09. Tolérance fautes de frappe — iboprofene + enalapril", "est ce que je peux prendre iboprofene avec mon traitement de tension enalapril ?"),
]

STATUS_LABELS = {
    "answered": ("Réponse sourcée et vérifiée", "ok"),
    "greeting": ("Assistant prêt", "ok"),
    "no_conclusion": ("Aucune conclusion certaine dans les sources", "warn"),
    "ambiguous": ("Ambiguïté détectée — précision requise", "warn"),
    "out_of_scope": ("Hors périmètre du catalogue Pharmeazor", "muted"),
    "tool_error": ("Erreur outil / repli explicite", "warn"),
}

_BAD_DCI_VALUES = {
    "", "ansm", "thesaurus_ansm", "index_ansm", "unknown", "none", "null", "na", "n/a", "autre",
}

_LLM_REFUSAL_PHRASES = (
    "je ne peux pas repondre",
    "ne peux donc pas repondre",
    "demande n est pas claire",
    "n est pas claire",
    "ne contient aucune",
    "ne contiennent aucune",
    "pas presente dans",
    "aucune information",
    "ne figure pas dans",
    "hors perimetre",
    "hors corpus",
    "cannot answer",
    "unable to answer",
    "does not contain",
    "not mentioned in the provided",
)


def _clean_resolved_drugs(items: list[Any]) -> list[str]:
    official = get_official_dcis()
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in items or []:
        raw = str(item or "").strip()
        if not raw:
            continue
        if re.match(r"^DRUG_\d+_", raw):
            raw = raw.split("_", 2)[-1]
        normed = norm_latin(raw)
        if not normed or normed in _BAD_DCI_VALUES:
            continue
        if normed in official:
            key = normed
        else:
            matched = sorted(detect_drugs(raw))
            if not matched:
                continue
            key = matched[0]
        if key not in seen:
            seen.add(key)
            cleaned.append(key)
    return cleaned

_STRETCH_KW = (
    {"width": "stretch"}
    if "width" in inspect.signature(st.button).parameters
    else {"use_container_width": True}
)


# ---------------------------------------------------------------------------
# Initialisation de session
# ---------------------------------------------------------------------------
def _init_state() -> None:
    defaults = {
        "dark_mode": False,
        "active_tab": "Accueil",
        "messages": [],
        "pending_prompt": None,
        "pipeline_mode": "Neuro-Symbolique",
        "use_llm": True,
        "use_cache": True,
        "k_docs": 5,
        "cmp_query": "Peut-on associer Voltarene et Losartan ? Quel est le niveau d'interaction ANSM ?",
        "cmp_mode_a": "LLM seul",
        "cmp_mode_b": "Neuro-Symbolique",
        "cmp_results": None,
        "cmp_auto_run": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()
# conserve les réglages des widgets d'un rerun à l'autre
for _key in ("use_llm", "use_cache", "k_docs", "dark_mode"):
    st.session_state[_key] = st.session_state[_key]


# ---------------------------------------------------------------------------
# Index complet en cache des chunks pour affichage intégral dans Sources
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def _load_full_chunks_index() -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    data_dir = ROOT / "data"
    candidate_files = sorted(
        list(data_dir.glob("**/chunks.jsonl")) + list(data_dir.glob("**/ansm_entries.jsonl"))
    )
    for fp in candidate_files:
        try:
            with fp.open("r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    obj = json.loads(line)
                    cid = str(obj.get("chunk_id") or "")
                    if cid and cid not in index:
                        index[cid] = obj
        except (OSError, json.JSONDecodeError):
            continue
    return index


# ---------------------------------------------------------------------------
# Styles : blanc et vert médical (clair par défaut, sombre en option)
# ---------------------------------------------------------------------------
_PALETTES = {
    "light": {
        "bg": "#F7FAF9", "side": "#FFFFFF", "card": "#FFFFFF", "sec": "#F0F5F3",
        "border": "#E2ECE9", "text": "#0F172A", "text_sec": "#475569",
        "primary": "#0F766E", "soft": "#E6F4F1", "ok": "#059669", "warn": "#92400E",
        "shadow": "0 1px 3px rgba(15, 23, 42, 0.04)",
    },
    "dark": {
        "bg": "#090F12", "side": "#0E171C", "card": "#101A20", "sec": "#15232A",
        "border": "#1B2C35", "text": "#F1F5F9", "text_sec": "#94A3B8",
        "primary": "#14B8A6", "soft": "#102A29", "ok": "#34D399", "warn": "#FCD34D",
        "shadow": "0 1px 3px rgba(0, 0, 0, 0.35)",
    },
}

# Icônes de navigation : SVG trait 1.5px, utilisées comme masques CSS
_NAV_ICONS = {
    "accueil": "<path d='M3 11l9-8 9 8M5 10v10h14V10'/>",
    "assistant": "<path d='M4 5h16v11H9l-5 4z'/>",
    "comparaison": "<path d='M4 4h6v16H4zM14 4h6v16h-6z'/>",
    "evaluation": "<path d='M5 20V11M12 20V4M19 20v-6'/>",
    "sources": "<path d='M5 4h11l3 3v13H5zM8 10h8M8 14h8'/>",
}


def _icon_css() -> str:
    rules = []
    for slug, shape in _NAV_ICONS.items():
        svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' "
               "stroke='black' stroke-width='1.5' stroke-linecap='round' stroke-linejoin='round'>"
               f"{shape}</svg>")
        url = "data:image/svg+xml," + urllib.parse.quote(svg)
        rules.append(
            f'.st-key-nav_{slug} button::before{{content:"";width:15px;height:15px;flex:none;'
            f'margin-right:10px;background:currentColor;'
            f'-webkit-mask:url("{url}") center/contain no-repeat;mask:url("{url}") center/contain no-repeat}}'
        )
    return "".join(rules)


def _inject_theme_css(theme: str, view: str) -> dict[str, str]:
    pal = _PALETTES[theme]
    variables = "".join(f"--ph-{k.replace('_', '-')}:{v};" for k, v in pal.items())
    width = "860px" if view == "Assistant" else "1080px"
    st.markdown(
        f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root{{{variables}}}
.stApp{{background:var(--ph-bg)!important;color:var(--ph-text);
  font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}}
.stApp p,.stApp li,.stApp label,.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp input,.stApp textarea,.stApp button{{
  font-family:'Inter',-apple-system,sans-serif}}
.stApp p,.stApp li,.stApp label,.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp td,.stApp th{{color:var(--ph-text)}}
[data-testid="stCaptionContainer"] p{{color:var(--ph-text-sec)!important}}
h1 a,h2 a,h3 a,h4 a,[data-testid="stHeaderActionElements"]{{display:none!important}}

header[data-testid="stHeader"]{{background:transparent!important}}
footer,#MainMenu,[data-testid="stMainMenu"],[data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"],[data-testid="stDecoration"]{{display:none!important}}
[data-testid="stExpandSidebarButton"],[data-testid="stSidebarCollapseButton"] button{{color:var(--ph-text-sec)!important}}
.block-container{{max-width:{width}!important;padding:3.2rem 1.5rem 2.5rem!important}}

/* Barre latérale */
[data-testid="stSidebar"]{{background:var(--ph-side)!important;border-right:1px solid var(--ph-border)}}
[data-testid="stSidebar"][aria-expanded="true"]{{width:270px!important;min-width:270px!important;max-width:270px!important}}
[data-testid="stSidebar"] hr{{margin:.5rem 0;border-color:var(--ph-border)}}
.ph-logo{{font-size:1.18rem;font-weight:700;letter-spacing:-.02em;color:var(--ph-text)}}
.ph-logo-sub{{font-size:.74rem;color:var(--ph-text-sec);margin:2px 0 6px}}
.ph-side-label{{font-size:.68rem;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--ph-text-sec)}}
.stApp .st-key-nav button{{justify-content:flex-start!important;border:0!important;border-left:2px solid transparent!important;
  background:transparent!important;box-shadow:none!important;font-weight:500!important;min-height:34px}}
.st-key-nav button>div{{justify-content:flex-start!important}}
.stApp .st-key-nav button[data-testid="stBaseButton-primary"]{{background:var(--ph-soft)!important;
  border-left-color:var(--ph-primary)!important}}
.stApp .st-key-nav button[data-testid="stBaseButton-primary"],
.stApp .st-key-nav button[data-testid="stBaseButton-primary"] p{{color:var(--ph-primary)!important;font-weight:700!important}}
.ph-status{{display:flex;align-items:center;gap:8px;font-size:.72rem;color:var(--ph-text-sec)}}
.ph-status i{{width:6px;height:6px;border-radius:50%;background:var(--ph-ok)}}
{_icon_css()}

/* Boutons */
button[data-testid^="stBaseButton-secondary"]{{
  background:var(--ph-card)!important;border:1px solid var(--ph-border)!important;color:var(--ph-text)!important}}
button[data-testid^="stBaseButton"]{{border-radius:8px!important;font-size:.83rem!important;
  transition:background .15s,border-color .15s,color .15s}}
button[data-testid^="stBaseButton"] p{{font-size:.83rem}}
button[data-testid^="stBaseButton-secondary"]:hover{{border-color:var(--ph-primary)!important;background:var(--ph-soft)!important}}
button[data-testid="stBaseButton-primary"]{{background:var(--ph-primary)!important;border:1px solid var(--ph-primary)!important}}
button[data-testid="stBaseButton-primary"],button[data-testid="stBaseButton-primary"] p{{color:#FFFFFF!important}}
[data-testid="stButtonGroup"] button{{border-radius:999px!important;margin:0!important;padding:5px 14px!important;
  background:var(--ph-card)!important;border:1px solid var(--ph-border)!important;color:var(--ph-text-sec)!important}}
[data-testid="stButtonGroup"] button p{{font-size:.8rem;color:inherit!important}}
[data-testid="stButtonGroup"] button[aria-checked="true"]{{background:var(--ph-soft)!important;
  border-color:var(--ph-primary)!important;color:var(--ph-primary)!important;font-weight:600}}
.st-key-mode_bar [data-testid="stButtonGroup"]{{display:flex;justify-content:center;width:100%}}
.st-key-mode_bar [data-testid="stButtonGroup"]>div{{justify-content:center;gap:6px}}

/* Champs, menus, bas de page */
[data-testid="stBottom"],[data-testid="stBottom"]>div,[data-testid="stBottomBlockContainer"]{{background:var(--ph-bg)!important}}
[data-testid="stBottomBlockContainer"]{{max-width:860px!important;padding-top:.6rem!important;padding-bottom:1.2rem!important}}
[data-testid="stChatInput"] div{{background:var(--ph-card)!important;border-color:var(--ph-border)}}
[data-testid="stChatInput"] textarea{{color:var(--ph-text)!important;caret-color:var(--ph-text)}}
[data-testid="stChatInput"] textarea::placeholder{{color:var(--ph-text-sec)!important}}
[data-testid="stTextInputRootElement"],[data-testid="stTextInputRootElement"] input,[data-testid="stSelectbox"] [role="group"],[data-testid="stSelectbox"] [role="group"] *,[data-baseweb="popover"] div,
[data-baseweb="popover"] ul,[data-testid="stSelectboxVirtualDropdown"]{{background-color:var(--ph-card)!important;
  color:var(--ph-text)!important;border-color:var(--ph-border)!important}}
[data-testid="stSelectbox"] input,[data-testid="stTextInput"] input,[data-baseweb="popover"] li,[role="option"]{{color:var(--ph-text)!important}}
[role="option"]:hover{{background:var(--ph-soft)!important}}

/* Conteneurs */
[data-testid="stExpander"] details{{background:var(--ph-card)!important;border:1px solid var(--ph-border)!important;border-radius:12px!important}}
[data-testid="stExpander"] summary{{color:var(--ph-text)!important;background:transparent!important}}
[data-testid="stChatMessage"]{{background:var(--ph-card)!important;border:1px solid var(--ph-border);
  border-radius:12px;padding:16px 20px!important;box-shadow:var(--ph-shadow)}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]){{background:var(--ph-soft)!important;
  border-color:transparent;margin-left:auto;width:fit-content;max-width:85%}}
[data-testid^="stChatMessageAvatar"]{{display:none!important}}
[data-testid="stTab"] p,button[data-baseweb="tab"] p{{font-size:.82rem;color:var(--ph-text-sec)}}
[data-testid="stTab"][aria-selected="true"] p,button[data-baseweb="tab"][aria-selected="true"] p{{color:var(--ph-primary);font-weight:600}}
[data-testid="stAlertContainer"]{{background:var(--ph-soft)!important}}
[data-testid="stAlertContainer"] p{{color:var(--ph-text)!important}}
[data-testid="stCode"] pre,.stApp code{{background:var(--ph-sec)!important}}
.stApp code,[data-testid="stCode"] code,[data-testid="stCode"] span{{color:var(--ph-text)!important}}
[data-testid="stJson"]{{background:#F8FAF9;border-radius:8px;padding:8px}}
.stMarkdown table{{width:100%;border-collapse:collapse;background:var(--ph-card)}}
.stMarkdown th,.stMarkdown td{{border:0!important;border-bottom:1px solid var(--ph-border)!important;padding:9px 12px;font-size:.82rem}}
.stMarkdown th{{background:var(--ph-sec)}}

/* Composants Pharmeazor */
.ph-hero{{text-align:center;padding:14px 8px 26px}}
.ph-hero-kicker{{font-size:.7rem;font-weight:600;letter-spacing:.11em;text-transform:uppercase;color:var(--ph-primary)}}
.ph-hero-title{{font-size:clamp(1.6rem,3.4vw,2.35rem);font-weight:700;letter-spacing:-.035em;line-height:1.15;margin:10px 0 12px}}
.ph-hero-body{{max-width:620px;margin:0 auto!important;line-height:1.6;font-size:.92rem;color:var(--ph-text-sec)!important}}
.ph-kpi-card,.ph-demo-card{{background:var(--ph-card);border:1px solid var(--ph-border);border-radius:12px;
  padding:16px 18px;box-shadow:var(--ph-shadow);transition:border-color .2s,transform .2s;margin-bottom:8px}}
.ph-kpi-card{{min-height:118px}}
.ph-demo-card{{min-height:172px}}
.ph-demo-card:hover{{border-color:var(--ph-primary);transform:translateY(-2px)}}
.ph-kpi-val{{font-size:1.5rem;font-weight:700;letter-spacing:-.02em;color:var(--ph-primary)}}
.ph-kpi-lbl{{font-size:.83rem;font-weight:600;margin-top:4px}}
.ph-kpi-sub,.ph-demo-desc{{font-size:.76rem;line-height:1.5;color:var(--ph-text-sec);margin-top:3px}}
.ph-demo-top{{display:flex;justify-content:space-between;gap:8px;margin-bottom:12px}}
.ph-demo-num{{font-size:.76rem;font-weight:700;color:var(--ph-primary)}}
.ph-demo-tag{{font-size:.68rem;font-weight:600;color:var(--ph-primary);background:var(--ph-soft);border-radius:999px;padding:2px 9px}}
.ph-demo-title{{font-size:.9rem;font-weight:600}}
.ph-badge-row{{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}}
.ph-badge{{display:inline-flex;align-items:center;gap:7px;padding:3px 10px;border-radius:999px;font-size:.73rem;
  font-weight:500;border:1px solid var(--ph-border);color:var(--ph-text-sec)}}
.ph-dot{{width:6px;height:6px;border-radius:50%;background:var(--ph-text-sec)}}
.ph-badge-ok .ph-dot{{background:var(--ph-ok)}} .ph-badge-warn .ph-dot{{background:var(--ph-warn)}}
.ph-badge-ok{{color:var(--ph-ok)}} .ph-badge-warn{{color:var(--ph-warn)}}
.ph-ribbon{{display:flex;flex-wrap:wrap;gap:16px;border-top:1px solid var(--ph-border);padding-top:10px;
  margin:6px 0;font-size:.75rem;color:var(--ph-text-sec)}}
.ph-ribbon strong{{color:var(--ph-primary)}}
.ph-cit-card{{background:var(--ph-sec);border:1px solid var(--ph-border);border-radius:12px;padding:12px 14px;margin-bottom:10px}}
.ph-cit-head{{font-size:.76rem;font-weight:600;margin-bottom:6px;color:var(--ph-text)}}
.ph-cit-head a{{color:var(--ph-primary)}}
.ph-cit-text{{font-size:.82rem;line-height:1.6;white-space:pre-wrap;color:var(--ph-text-sec)}}
.ph-bar-wrap{{margin-bottom:16px}}
.ph-bar-head{{display:flex;justify-content:space-between;gap:12px;font-size:.82rem;font-weight:600;margin-bottom:6px;color:var(--ph-text)}}
.ph-bar-track{{height:6px;background:var(--ph-border);border-radius:999px;overflow:hidden}}
.ph-bar-fill{{height:100%;background:var(--ph-primary);border-radius:999px;animation:ph-grow .9s ease-out both}}
@keyframes ph-grow{{from{{width:0}}}}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important;transition:none!important}}}}
</style>
""",
        unsafe_allow_html=True,
    )
    return pal


# ---------------------------------------------------------------------------
# Exécution unifiée des 5 Modes réels
# ---------------------------------------------------------------------------
def _load_json_cache(path: Path) -> dict[str, Any]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def _save_json_cache(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _call_groq_raw(system_prompt: str, user_prompt: str, *, temperature: float = 0.0) -> str:
    _load_dotenv()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY manquante dans .env")
    body = {
        "model": RAG_MODEL_NAME,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    req = urllib.request.Request(
        RAG_GROQ_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Pharmeazor-UI/2.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"])


def _run_llm_only_mode(prompt: str, *, use_llm: bool, use_cache: bool) -> dict[str, Any]:
    t0 = time.perf_counter()
    if not use_llm:
        return {
            "query": prompt,
            "mode_label": "LLM seul",
            "synthesis_label": "Déterministe (inactif)",
            "status": "no_conclusion",
            "answer": (
                "Le mode **LLM seul** nécessite l'activation de **Synthèse LLM (Groq)** "
                "(aucun index documentaire ni graphe n'est interrogé dans ce mode)."
            ),
            "resolved_drugs": [],
            "citations": [],
            "conflicts": [],
            "symbolic_findings": [],
            "tools_used": [],
            "trace": {},
            "safety_notice": SAFETY_NOTICE,
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    cache_key = hashlib.sha256(
        json.dumps({"model": RAG_MODEL_NAME, "mode": "llm_only", "q": prompt.strip()}, sort_keys=True).encode("utf-8")
    ).hexdigest()
    cache = _load_json_cache(LLM_SEUL_CACHE_PATH) if use_cache else {}
    if use_cache and cache_key in cache:
        ans = cache[cache_key]
        synth = "Groq LLM (cache)"
    else:
        try:
            ans = _call_groq_raw(LLM_ONLY_SYSTEM_PROMPT, prompt, temperature=0.0)
            if use_cache:
                cache[cache_key] = ans
                _save_json_cache(LLM_SEUL_CACHE_PATH, cache)
            synth = "Groq LLM"
        except (EnvironmentError, urllib.error.URLError, TimeoutError, OSError) as exc:
            return {
                "query": prompt,
                "mode_label": "LLM seul",
                "synthesis_label": "Erreur réseau / clé API",
                "status": "tool_error",
                "answer": f"Appel Groq indisponible pour LLM seul ({type(exc).__name__}: {exc}).",
                "resolved_drugs": [],
                "citations": [],
                "conflicts": [],
                "symbolic_findings": [],
                "tools_used": [],
                "trace": {},
                "safety_notice": SAFETY_NOTICE,
                "latency_s": round(time.perf_counter() - t0, 3),
            }

    return {
        "query": prompt,
        "mode_label": "LLM seul",
        "synthesis_label": synth,
        "status": "answered",
        "answer": ans,
        "resolved_drugs": [],
        "citations": [],
        "conflicts": [],
        "symbolic_findings": [],
        "tools_used": [],
        "trace": {
            "entities_resolved": [],
            "documents_retrieved": [],
            "graph_paths": [],
            "rules_triggered": [],
            "tools_used": [{"tool": f"groq_llm:{RAG_MODEL_NAME}", "status": "success"}],
            "steps": [{"step": "llm_only_generation", "order": 1, "status": "success", "summary": "Sans RAG ni graphe"}],
        },
        "safety_notice": SAFETY_NOTICE,
        "latency_s": round(time.perf_counter() - t0, 3),
    }


def _run_single_retriever_mode(
    prompt: str,
    mode_name: str,
    retriever_fn,
    *,
    k_docs: int,
    use_llm: bool,
    use_cache: bool,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    detected_drugs = detect_drugs(prompt)
    resolved_classes = resolve_therapeutic_class(prompt) if not detected_drugs else []
    in_cat_classes = [c for c in resolved_classes if c.get("in_catalogue")]
    out_cat_classes = [c for c in resolved_classes if not c.get("in_catalogue")]
    if out_cat_classes and not detected_drugs and not in_cat_classes:
        labels = ", ".join(str(c["label"]) for c in out_cat_classes)
        return {
            "query": prompt,
            "mode_label": mode_name,
            "synthesis_label": "Garde-fou clinique",
            "status": "out_of_scope",
            "answer": (
                f"La classe thérapeutique identifiée ({labels}) ne fait pas partie du catalogue "
                "actuel des 40 médicaments de Pharmeazor (antalgiques/AINS, antibiotiques et antihypertenseurs)."
            ),
            "resolved_drugs": [],
            "citations": [],
            "conflicts": [],
            "symbolic_findings": [],
            "tools_used": [],
            "trace": {},
            "safety_notice": SAFETY_NOTICE,
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    search_query = f"{prompt} {in_cat_classes[0]['label']}" if (in_cat_classes and not detected_drugs) else prompt
    chunks = retriever_fn(search_query, k=k_docs) or []

    if chunks and not detected_drugs and not in_cat_classes:
        if mode_name == "BM25":
            max_sc = max((float(c.get("score") or 0.0) for c in chunks), default=0.0)
            is_low_rel = max_sc < 10.0
        else:
            max_sc = max(
                (float(c.get("semantic_raw_score") or c.get("score") or 0.0) for c in chunks),
                default=0.0,
            )
            is_low_rel = max_sc < 0.825
        if is_low_rel:
            return {
                "query": prompt,
                "mode_label": mode_name,
                "synthesis_label": "Seuil de pertinence",
                "status": "no_conclusion",
                "answer": (
                    f"Les passages remontés par {mode_name} ont un score de pertinence insuffisant "
                    "et ne permettent pas de répondre de manière fiable à cette demande."
                ),
                "resolved_drugs": [],
                "citations": [],
                "conflicts": [],
                "symbolic_findings": [],
                "tools_used": [],
                "trace": {},
                "safety_notice": SAFETY_NOTICE,
                "latency_s": round(time.perf_counter() - t0, 3),
            }

    citations = []
    docs_trace = []
    for c in chunks:
        cid = str(c.get("chunk_id") or "")
        src = str(c.get("source_name") or c.get("source") or "Corpus")
        raw_sc = c.get("score")
        citations.append({
            "chunk_id": cid,
            "source": src,
            "tier": int(c.get("tier") or 3),
            "version_date": str(c.get("version_date") or ""),
            "excerpt": str(c.get("text") or "")[:320].strip(),
            "score": round(float(raw_sc), 4) if raw_sc is not None else None,
        })
        docs_trace.append({
            "chunk_id": cid,
            "source": src,
            "version_date": str(c.get("version_date") or "") or None,
            "score": round(float(raw_sc), 4) if raw_sc is not None else None,
        })

    if not chunks:
        return {
            "query": prompt,
            "mode_label": mode_name,
            "synthesis_label": "Déterministe",
            "status": "no_conclusion",
            "answer": f"Aucun passage pertinent trouvé via {mode_name}.",
            "resolved_drugs": [],
            "citations": [],
            "conflicts": [],
            "symbolic_findings": [],
            "tools_used": [],
            "trace": {},
            "safety_notice": SAFETY_NOTICE,
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    synth_label = "Déterministe (extractif)"
    if use_llm:
        lang = _detect_query_language(prompt)
        cache_path = ROOT / "data" / "llm_cache.json"
        ckey = hashlib.sha256(
            json.dumps(
                {"model": RAG_MODEL_NAME, "mode": mode_name, "q": prompt.strip(), "cids": [c.get("chunk_id") for c in chunks]},
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        cache = _load_json_cache(cache_path) if use_cache else {}
        if use_cache and ckey in cache:
            answer = str(cache[ckey])
            synth_label = "Groq LLM (cache)"
        else:
            try:
                ctx_txt = _format_context(chunks)
                answer = _call_groq_raw(
                    RAG_SYSTEM_PROMPT,
                    f"CONTEXTE :\n{ctx_txt}\n\nQUESTION ({lang.upper()}) :\n{prompt}",
                    temperature=0.1,
                )
                if use_cache:
                    cache[ckey] = answer
                    _save_json_cache(cache_path, cache)
                synth_label = "Groq LLM"
            except (EnvironmentError, urllib.error.URLError, TimeoutError, OSError):
                answer = _format_extractive_answer(mode_name, chunks)
                synth_label = "Déterministe (repli)"
    else:
        answer = _format_extractive_answer(mode_name, chunks)

    status_out = "answered"
    ans_norm = norm_latin(answer)
    if any(phrase in ans_norm for phrase in _LLM_REFUSAL_PHRASES):
        status_out = "no_conclusion"

    if status_out == "no_conclusion" and not detected_drugs:
        drugs: list[str] = []
    else:
        drugs = _clean_resolved_drugs(sorted(detected_drugs) if detected_drugs else [c.get("drug") for c in chunks])

    return {
        "query": prompt,
        "mode_label": mode_name,
        "synthesis_label": synth_label,
        "status": status_out,
        "answer": answer,
        "resolved_drugs": drugs,
        "citations": citations,
        "conflicts": [],
        "symbolic_findings": [],
        "tools_used": [],
        "trace": {
            "entities_resolved": [{"dci_fr": d, "status": "retrieved"} for d in drugs],
            "documents_retrieved": docs_trace,
            "graph_paths": [],
            "rules_triggered": [],
            "tools_used": [{"tool": mode_name, "status": "success", "count": len(chunks)}],
            "steps": [{"step": f"{mode_name.lower()}_retrieval", "order": 1, "status": "success", "summary": f"{len(chunks)} extraits"}],
        },
        "safety_notice": SAFETY_NOTICE,
        "latency_s": round(time.perf_counter() - t0, 3),
    }


def _format_extractive_answer(mode_name: str, chunks: list[dict[str, Any]]) -> str:
    lines = [f"**Synthèse extractive ({mode_name}, top {len(chunks)}) :**"]
    for i, c in enumerate(chunks[:3], 1):
        src = c.get("source_name") or c.get("source") or "Corpus"
        sec = c.get("section") or "N/A"
        cid = c.get("chunk_id") or ""
        sc = c.get("score")
        sc_txt = f" (score `{float(sc):.4f}`)" if sc is not None else ""
        excerpt = str(c.get("text") or "")[:280].strip().replace("\n", " ")
        lines.append(f"{i}. **{src} · {sec}**{sc_txt} — {excerpt} `[{src} | {sec} | {cid}]`")
    return "\n\n".join(lines)


def _execute_mode(
    prompt: str,
    mode: str,
    *,
    k_docs: int,
    use_llm: bool,
    use_cache: bool,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    greet_lang = detect_greeting(prompt)
    if greet_lang is not None:
        return {
            "query": prompt,
            "mode_label": mode,
            "synthesis_label": "Accueil conversationnel",
            "status": "greeting",
            "answer": build_greeting_response(greet_lang),
            "resolved_drugs": [],
            "citations": [],
            "conflicts": [],
            "symbolic_findings": [],
            "tools_used": [],
            "trace": {},
            "safety_notice": "",
            "latency_s": round(time.perf_counter() - t0, 3),
        }

    if mode != "Neuro-Symbolique":
        symp = detect_symptom_intent(prompt)
        if symp is not None:
            return {
                "query": prompt,
                "mode_label": mode,
                "synthesis_label": "Garde-fou clinique",
                "status": "out_of_scope",
                "answer": build_symptom_refusal_response(symp),
                "resolved_drugs": [],
                "citations": [],
                "conflicts": [],
                "symbolic_findings": [],
                "tools_used": [],
                "trace": {},
                "safety_notice": SAFETY_NOTICE,
                "latency_s": round(time.perf_counter() - t0, 3),
            }

    if mode == "LLM seul":
        return _run_llm_only_mode(prompt, use_llm=use_llm, use_cache=use_cache)
    if mode == "BM25":
        return _run_single_retriever_mode(
            prompt, "BM25", bm25_search, k_docs=k_docs, use_llm=use_llm, use_cache=use_cache
        )
    if mode == "Embeddings":
        return _run_single_retriever_mode(
            prompt, "Embeddings", semantic_search, k_docs=k_docs, use_llm=use_llm, use_cache=use_cache
        )
    if mode == "RAG Hybride":
        try:
            rag_res = answer_question(
                query=prompt,
                k=k_docs,
                use_cache=use_cache,
                include_trace=True,
                fallback_on_error=True,
            )
            verif = rag_res.get("verification") or {}
            cited_ids = set(verif.get("cited_chunk_ids") or [])
            cits = []
            for s in rag_res.get("sources") or []:
                cid = str(s.get("chunk_id") or "")
                if not cited_ids or cid in cited_ids:
                    cits.append({
                        "chunk_id": cid,
                        "source": s.get("source_name") or s.get("source") or "Corpus",
                        "tier": s.get("tier") or 3,
                        "version_date": s.get("version_date") or "",
                        "excerpt": f"Section : {s.get('section') or 'N/A'} | DCI : {s.get('drug') or 'N/A'}",
                    })
            status = "out_of_scope" if rag_res.get("refused") else "answered"
            rag_resolved = _clean_resolved_drugs(sorted(detect_drugs(prompt))) if not rag_res.get("refused") else []
            return {
                "query": prompt,
                "mode_label": "RAG Hybride",
                "synthesis_label": "Groq LLM (cache)" if rag_res.get("cached") else "Groq LLM",
                "status": status,
                "answer": rag_res.get("answer", ""),
                "resolved_drugs": rag_resolved,
                "citations": cits,
                "conflicts": (rag_res.get("trace") or {}).get("conflicts", []),
                "symbolic_findings": [],
                "tools_used": [],
                "trace": rag_res.get("trace") or {},
                "safety_notice": SAFETY_NOTICE,
                "latency_s": round(time.perf_counter() - t0, 3),
            }
        except (EnvironmentError, urllib.error.URLError, TimeoutError, OSError) as exc:
            return {
                "query": prompt,
                "mode_label": "RAG Hybride",
                "synthesis_label": "Erreur réseau / clé API",
                "status": "tool_error",
                "answer": f"RAG Hybride impossible sans connexion Groq ({type(exc).__name__}: {exc}). Utilisez le mode Neuro-Symbolique avec Synthèse LLM désactivée.",
                "resolved_drugs": [],
                "citations": [],
                "conflicts": [],
                "symbolic_findings": [],
                "tools_used": [],
                "trace": {},
                "safety_notice": SAFETY_NOTICE,
                "latency_s": round(time.perf_counter() - t0, 3),
            }

    res = reason_and_answer(
        query=prompt,
        k=k_docs,
        use_llm=use_llm,
        use_cache=use_cache,
        include_trace=True,
        fallback_on_error=True,
    )
    res["mode_label"] = "Neuro-Symbolique"
    res["synthesis_label"] = "Groq LLM" if use_llm else "Déterministe"
    res["latency_s"] = round(time.perf_counter() - t0, 3)
    return res


# ---------------------------------------------------------------------------
# Graphe Graphviz des chemins de raisonnement
# ---------------------------------------------------------------------------
def _build_graphviz_dot(findings: list[dict[str, Any]], pal: dict[str, str]) -> str | None:
    edges_seen: set[tuple[str, str, str]] = set()
    nodes_seen: set[str] = set()
    for f in findings:
        path = f.get("path") or []
        if len(path) < 3:
            continue
        for i in range(0, len(path) - 2, 2):
            u = str(path[i])
            rel = str(path[i + 1])
            v = str(path[i + 2])
            nodes_seen.update((u, v))
            edges_seen.add((u, rel, v))

    if not edges_seen:
        return None

    def _short(nid: str) -> str:
        clean = re.sub(r"^(DRUG_\d+_|BRAND_|CLS_|IND_|CI_)", "", nid)
        clean = clean.replace("_", " ").strip()
        return (clean[:30] + "...") if len(clean) > 33 else clean

    lines = [
        "digraph Pharmeazor {",
        f'  graph [bgcolor="transparent", rankdir=LR, pad="0.2"];',
        f'  node [shape=box, style="rounded,filled", fillcolor="{pal["soft"]}", color="{pal["primary"]}", fontcolor="{pal["text"]}", fontname="Inter", fontsize=10];',
        f'  edge [color="{pal["primary"]}", fontcolor="{pal["text_sec"]}", fontname="Inter", fontsize=9];',
    ]
    for n in sorted(nodes_seen):
        safe_id = n.replace('"', '\\"')
        safe_lbl = _short(n).replace('"', '\\"')
        lines.append(f'  "{safe_id}" [label="{safe_lbl}"];')
    for u, rel, v in sorted(edges_seen):
        su, sv, sr = u.replace('"', '\\"'), v.replace('"', '\\"'), rel.replace('"', '\\"')
        lines.append(f'  "{su}" -> "{sv}" [label=" {sr} "];')
    lines.append("}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Rendu unifié des réponses & preuves (Assistant & Comparaison)
# ---------------------------------------------------------------------------
_EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+[ \t]?"
)


def _no_emoji(text: Any) -> str:
    return _EMOJI_RE.sub("", str(text))


def _render_result_card(
    payload: dict[str, Any],
    *,
    key_prefix: str,
    pal: dict[str, str],
) -> None:
    status = payload.get("status") or "no_conclusion"
    tools_used = payload.get("tools_used") or []
    badge_text, badge_cls = STATUS_LABELS.get(status, (f"Statut : {status}", "warn"))
    if tools_used and status == "no_conclusion":
        badge_text = f"Vérification clinique déterministe ({len(tools_used)} outil(s))"
        badge_cls = "ok"

    mode_lbl = html.escape(str(payload.get("mode_label") or "Neuro-Symbolique"))
    synth_lbl = html.escape(str(payload.get("synthesis_label") or "Groq LLM"))
    lat_s = payload.get("latency_s")
    lat_badge = f'<span class="ph-badge ph-badge-meta">{lat_s:.2f} s</span>' if lat_s is not None else ""

    resolved = payload.get("resolved_drugs") or []
    dci_clean = _clean_resolved_drugs(resolved)
    dci_badge = (
        f'<span class="ph-badge ph-badge-meta">DCI : {html.escape(", ".join(dci_clean))}</span>'
        if dci_clean
        else ""
    )

    st.markdown(
        f'<div class="ph-badge-row">'
        f'<span class="ph-badge ph-badge-{badge_cls}"><span class="ph-dot"></span>{html.escape(badge_text)}</span>'
        f'<span class="ph-badge ph-badge-meta">{mode_lbl} · {synth_lbl}</span>'
        f"{dci_badge}{lat_badge}"
        f"</div>",
        unsafe_allow_html=True,
    )

    raw_answer = str(payload.get("answer") or "_Aucune réponse produite._")
    for suffix in (
        f"\n\n{SAFETY_NOTICE}",
        f"\n{SAFETY_NOTICE}",
        f"\n\nRappel sécurité : {SAFETY_NOTICE}",
        f"\nRappel sécurité : {SAFETY_NOTICE}",
        SAFETY_NOTICE,
    ):
        if raw_answer.rstrip().endswith(suffix):
            raw_answer = raw_answer.rstrip()[:-len(suffix)].rstrip()

    if tools_used and status == "no_conclusion":
        st.markdown("**Synthèse des outils cliniques :**")
        for t in tools_used:
            out = t.get("output") or {}
            msg = out.get("alert") or out.get("message") or out.get("complementary_note") or "Exécuté"
            st.markdown(f"- `{t.get('tool_name')}` : {_no_emoji(msg)}")
    else:
        st.markdown(_no_emoji(raw_answer) or "_Aucune réponse produite._")

    notice_txt = str(payload.get("safety_notice") if payload.get("safety_notice") is not None else SAFETY_NOTICE).strip()
    if status != "greeting" and notice_txt:
        st.caption(notice_txt)

    citations = payload.get("citations") or []
    conflicts = payload.get("conflicts") or []
    findings = payload.get("symbolic_findings") or []
    trace = payload.get("trace") or {}

    counters = [("DCI", dci_clean), ("Règles", findings), ("Citations", citations),
                ("Conflits", conflicts), ("Outils", tools_used)]
    shown = "".join(f"<span>{name} : <strong>{len(v)}</strong></span>" for name, v in counters if v)
    if status != "greeting" and shown:
        st.markdown(f'<div class="ph-ribbon">{shown}</div>', unsafe_allow_html=True)

    has_details = status != "greeting" and any([citations, conflicts, findings, tools_used, trace])
    if not has_details:
        return

    with st.expander("Preuves, Graphe & Trace", expanded=False):
        t_src, t_reas, t_conf, t_tools, t_trace = st.tabs([
            f"Sources ({len(citations)})",
            f"Raisonnement ({len(findings)})",
            f"Conflits ({len(conflicts)})",
            f"Outils ({len(tools_used)})",
            "Trace",
        ])

        with t_src:
            if not citations:
                st.info("Aucune citation documentaire attachée à cette réponse.")
            else:
                full_idx = _load_full_chunks_index()
                for idx, cit in enumerate(citations, 1):
                    cid = str(cit.get("chunk_id") or "")
                    chunk_full = full_idx.get(cid) or {}
                    src = html.escape(str(cit.get("source") or chunk_full.get("source_name") or "Source"))
                    tier = html.escape(str(cit.get("tier") or chunk_full.get("tier") or "?"))
                    raw_vdate = str(cit.get("version_date") or chunk_full.get("version_date") or "").strip()
                    raw_cdate = str(cit.get("collected") or chunk_full.get("collected") or chunk_full.get("download_date") or "").strip()
                    ver_part = (
                        f" · Version {html.escape(raw_vdate)}"
                        if raw_vdate and raw_vdate.lower() not in ("none", "n/a")
                        else ""
                    )
                    col_part = (
                        f" · Collecté {html.escape(raw_cdate)}"
                        if raw_cdate and raw_cdate.lower() not in ("none", "n/a")
                        else ""
                    )
                    sec = html.escape(str(chunk_full.get("section") or ""))
                    sec_part = f" · {sec}" if sec else ""
                    sc_val = cit.get("score")
                    sc_part = f" · Score {sc_val}" if sc_val is not None else ""
                    full_text = str(chunk_full.get("text") or cit.get("excerpt") or cit.get("citation") or "")
                    url_val = str(chunk_full.get("url") or "").strip()
                    url_html = (
                        f' · <a href="{html.escape(url_val)}" target="_blank">Lien source</a>'
                        if url_val.startswith("http")
                        else ""
                    )
                    st.markdown(
                        f'<div class="ph-cit-card">'
                        f'<div class="ph-cit-head">[{idx:02d}] {src} · Tier {tier}{ver_part}{col_part}{sec_part}{sc_part} · <code>{html.escape(cid)}</code>{url_html}</div>'
                        f'<div class="ph-cit-text">{html.escape(full_text)}</div>'
                        f"</div>",
                        unsafe_allow_html=True,
                    )

        with t_reas:
            if not findings:
                st.info("Aucune règle symbolique ni traversée multi-sauts déclenchée.")
            else:
                dot_src = _build_graphviz_dot(findings, pal)
                if dot_src:
                    try:
                        st.graphviz_chart(dot_src)
                    except Exception:
                        pass
                for f in findings:
                    lvl = f" · niveau ANSM : `{f.get('niveau_ansm')}`" if f.get("niveau_ansm") else ""
                    st.markdown(f"- **`{f.get('rule')}`**{lvl} — {_no_emoji(f.get('conclusion', ''))}")
                    if f.get("path"):
                        st.code(" -> ".join(str(p) for p in f["path"]), language="text")

        with t_conf:
            if not conflicts:
                st.info("Aucun conflit entre sources ou versions détecté.")
            else:
                for cf in conflicts:
                    st.markdown(
                        f"- **Type :** `{cf.get('type', 'conflit')}` · "
                        f"**Règle :** `{cf.get('resolution_rule', '')}` · "
                        f"**Retenu :** `{cf.get('winner', '')}`"
                    )
                    st.json(cf)

        with t_tools:
            if not tools_used:
                st.info("Aucun outil clinique déclenché sur cette requête.")
            else:
                for tl in tools_used:
                    out = tl.get("output") or {}
                    prov = out.get("provenance")
                    prov_str = f" · provenance=`{prov}`" if prov else ""
                    st.markdown(
                        f"**`{tl.get('tool_name', 'outil')}`** — statut `{tl.get('status', 'unknown')}`"
                        f"{prov_str} ({tl.get('latency_ms', 0)} ms)"
                    )
                    ci, co = st.columns(2)
                    with ci:
                        st.caption("Entrées")
                        st.json(tl.get("input", {}))
                    with co:
                        st.caption("Sortie")
                        st.json(out)

        with t_trace:
            md_trace = (
                format_trace_markdown(payload)
                if trace
                else f"# Trace Pharmeazor\n\nStatut : `{status}`\n"
            )
            st.markdown(_no_emoji(md_trace))
            dl1, dl2 = st.columns(2)
            with dl1:
                st.download_button(
                    "Télécharger JSON",
                    data=json.dumps(payload, ensure_ascii=False, indent=2),
                    file_name=f"pharmeazor_{key_prefix}.json",
                    mime="application/json",
                    key=f"dl_json_{key_prefix}",
                    **_STRETCH_KW,
                )
            with dl2:
                st.download_button(
                    "Télécharger Markdown",
                    data=md_trace,
                    file_name=f"pharmeazor_{key_prefix}.md",
                    mime="text/markdown",
                    key=f"dl_md_{key_prefix}",
                    **_STRETCH_KW,
                )


# ---------------------------------------------------------------------------
# Barre latérale : identité, navigation, réglages, thème
# ---------------------------------------------------------------------------
_NAV_SLUGS = dict(zip(NAV_TABS, _NAV_ICONS))


def _go(view: str) -> None:
    st.session_state["active_tab"] = view


def _new_chat() -> None:
    st.session_state["messages"] = []
    st.session_state["pending_prompt"] = None
    _go("Assistant")


def _render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            '<div class="ph-logo">NeuroPharma</div>'
            '<div class="ph-logo-sub">Système Neuro-Symbolique · 40 DCI</div>',
            unsafe_allow_html=True,
        )
        st.button("+ Nouvelle conversation", type="primary", key="btn_new_chat",
                  on_click=_new_chat, **_STRETCH_KW)
        st.divider()
        with st.container(key="nav"):
            for name in NAV_TABS:
                st.button(name, key=f"nav_{_NAV_SLUGS[name]}", on_click=_go, args=(name,),
                          type="primary" if st.session_state["active_tab"] == name else "secondary",
                          **_STRETCH_KW)
        st.divider()
        st.markdown('<div class="ph-side-label">Paramètres du moteur</div>', unsafe_allow_html=True)
        forced = (st.session_state["active_tab"] == "Assistant"
                  and st.session_state["pipeline_mode"] == "RAG Hybride")
        st.toggle("Synthèse LLM (Groq)", key="use_llm", disabled=forced,
                  help="Désactivé : mode déterministe sans appel au modèle. "
                       "Le RAG Hybride utilise toujours le modèle.")
        st.toggle("Cache disque", key="use_cache",
                  help="Réutilise les caches locaux data/llm_*_cache.json et openfda_cache.json.")
        st.slider("Extraits RAG (k)", 3, 10, key="k_docs")
        st.divider()
        st.toggle("Mode sombre", key="dark_mode")
        st.markdown('<div class="ph-status"><i></i>MIPH · ANPP · ANSM · EMA</div>', unsafe_allow_html=True)


def _hero(kicker: str, title: str, body: str = "") -> None:
    body_html = f'<p class="ph-hero-body">{body}</p>' if body else ""
    st.markdown(
        f'<div class="ph-hero"><div class="ph-hero-kicker">{kicker}</div>'
        f'<div class="ph-hero-title">{title}</div>{body_html}</div>',
        unsafe_allow_html=True,
    )


def _kpi(val: str, label: str, sub: str) -> None:
    st.markdown(
        f'<div class="ph-kpi-card"><div class="ph-kpi-val">{val}</div>'
        f'<div class="ph-kpi-lbl">{label}</div><div class="ph-kpi-sub">{sub}</div></div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Vue 1 : Accueil
# ---------------------------------------------------------------------------
def _run_demo(card: dict[str, str]) -> None:
    _go(card["target_tab"])
    if card["target_tab"] == "Assistant" and card["query"]:
        st.session_state["pending_prompt"] = card["query"]
    elif card["target_tab"] == "Comparaison" and card["query"]:
        st.session_state["cmp_query"] = card["query"]
        st.session_state["cmp_auto_run"] = True


def _render_accueil() -> None:
    _hero(
        "Architecture neuro-symbolique · Marché algérien",
        "L'information pharmaceutique,<br>avec sa preuve.",
        "Recherche hybride, graphe de connaissances, règles symboliques et calculateurs cliniques "
        "déterministes. Outil d'aide documentaire : ne remplace pas l'avis d'un professionnel de santé.",
    )
    kpis = [
        ("40 DCI", "Catalogue couvert", "14 ANPP · 25 EMA/DailyMed · 1 MIPH seule"),
        ("12/12", "Ablation", "contre 6/12 (RAG) et 3/12 (LLM seul)"),
        ("117/117", "Citations", "aucun chunk_id inventé sur eval_week5"),
        ("72+", "Tests PASS", "unitaires et intégration, S3 à S5"),
    ]
    for col, kpi in zip(st.columns(4), kpis):
        with col:
            _kpi(*kpi)

    st.markdown("#### Scénarios de soutenance")
    for start in (0, 3):
        for col, card in zip(st.columns(3), DEMO_CARDS[start:start + 3]):
            with col:
                st.markdown(
                    f'<div class="ph-demo-card"><div class="ph-demo-top">'
                    f'<span class="ph-demo-num">{card["num"]}</span>'
                    f'<span class="ph-demo-tag">{html.escape(card["tag"])}</span></div>'
                    f'<div class="ph-demo-title">{html.escape(card["title"])}</div>'
                    f'<div class="ph-demo-desc">{html.escape(card["desc"])}</div></div>',
                    unsafe_allow_html=True,
                )
                st.button("Exécuter →", key=f"demo_btn_{card['id']}", on_click=_run_demo, args=(card,))


# ---------------------------------------------------------------------------
# Vue 2 : Assistant
# ---------------------------------------------------------------------------
def _queue_prompt(text: str) -> None:
    st.session_state["pending_prompt"] = text


def _render_assistant(pal: dict[str, str]) -> None:
    bottom = getattr(st, "bottom", None) or getattr(st, "_bottom", None) or st.container()
    with bottom:
        with st.container(key="mode_bar"):
            chosen = st.segmented_control(
                "Architecture",
                options=FIVE_MODES,
                default=st.session_state["pipeline_mode"],
                label_visibility="collapsed",
                key="ctrl_pipeline_mode",
            )
        if chosen and chosen != st.session_state["pipeline_mode"]:
            st.session_state["pipeline_mode"] = chosen
            st.rerun()  # la barre latérale dépend du mode choisi
        user_typed = st.chat_input("Posez votre question pharmaceutique (FR / EN / AR)...")

    with st.container(border=True):
        c_sel, c_btn = st.columns([4, 1], vertical_alignment="bottom")
        chip_map = dict(QUICK_CHIPS)
        with c_sel:
            selected_lbl = st.selectbox(
                "Scénarios de démonstration (Soutenance)",
                options=list(chip_map.keys()),
                key="assistant_demo_selector",
            )
        with c_btn:
            if st.button("Tester →", type="primary", key="btn_run_selected_chip", **_STRETCH_KW):
                st.session_state["pending_prompt"] = chip_map[selected_lbl]
                st.rerun()

    pending = st.session_state.pop("pending_prompt", None)
    prompt = (user_typed or pending or "").strip()

    if not st.session_state["messages"] and not prompt:
        _hero("Assistant", "Que souhaitez-vous vérifier ?")

    for idx, msg in enumerate(st.session_state["messages"]):
        with st.chat_message(msg["role"]):
            if msg["role"] == "user":
                st.markdown(msg["content"])
            else:
                _render_result_card(msg["payload"], key_prefix=f"chat_{idx}", pal=pal)

    if prompt:
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner(f"Exécution ({st.session_state['pipeline_mode']}) et vérification..."):
                payload = _execute_mode(
                    prompt,
                    st.session_state["pipeline_mode"],
                    k_docs=int(st.session_state["k_docs"]),
                    use_llm=bool(st.session_state["use_llm"]),
                    use_cache=bool(st.session_state["use_cache"]),
                )
            _render_result_card(payload, key_prefix=f"chat_{len(st.session_state['messages'])}", pal=pal)
        st.session_state["messages"].append({"role": "assistant", "payload": payload})


# ---------------------------------------------------------------------------
# Vue 3 : Comparaison
# ---------------------------------------------------------------------------
def _render_comparaison(pal: dict[str, str]) -> None:
    _hero("Comparaison", "Deux architectures, une même question",
          "Les réglages du moteur se trouvent dans la barre latérale.")
    q_cmp = st.text_input("Question clinique", value=st.session_state["cmp_query"], key="cmp_question_input")
    st.session_state["cmp_query"] = q_cmp

    c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment="bottom")
    with c1:
        st.session_state["cmp_mode_a"] = st.selectbox(
            "Système A", FIVE_MODES, index=FIVE_MODES.index(st.session_state["cmp_mode_a"]), key="cmp_select_a")
    with c2:
        st.session_state["cmp_mode_b"] = st.selectbox(
            "Système B", FIVE_MODES, index=FIVE_MODES.index(st.session_state["cmp_mode_b"]), key="cmp_select_b")
    with c3:
        run_cmp = st.button("Comparer →", type="primary", key="btn_run_cmp", **_STRETCH_KW)

    auto_run = st.session_state.pop("cmp_auto_run", False)
    if (run_cmp or auto_run) and q_cmp.strip():
        with st.spinner("Exécution comparative A et B..."):
            st.session_state["cmp_results"] = tuple(
                _execute_mode(
                    q_cmp.strip(),
                    st.session_state[mode_key],
                    k_docs=int(st.session_state["k_docs"]),
                    use_llm=bool(st.session_state["use_llm"]),
                    use_cache=bool(st.session_state["use_cache"]),
                )
                for mode_key in ("cmp_mode_a", "cmp_mode_b")
            )

    if st.session_state.get("cmp_results"):
        for col, tag, res in zip(st.columns(2), "AB", st.session_state["cmp_results"]):
            with col, st.container(border=True):
                st.markdown(f"**Système {tag} — {res.get('mode_label')}**")
                _render_result_card(res, key_prefix=f"cmp_{tag.lower()}", pal=pal)


# ---------------------------------------------------------------------------
# Vue 4 : Évaluation
# ---------------------------------------------------------------------------
def _render_progress_bar(label: str, right_txt: str, pct: float) -> None:
    st.markdown(
        f'<div class="ph-bar-wrap">'
        f'<div class="ph-bar-head"><span>{html.escape(label)}</span><span>{html.escape(right_txt)}</span></div>'
        f'<div class="ph-bar-track"><div class="ph-bar-fill" style="width:{max(0.0, min(100.0, pct)):.1f}%;"></div></div>'
        f"</div>",
        unsafe_allow_html=True,
    )


def _render_evaluation() -> None:
    _hero("Évaluation", "Résultats mesurés et limites")
    st.markdown("#### Ablation (semaine 4)")
    st.caption("`data/eval_reasoning_hard.json` : 12 questions difficiles hors réglage.")
    with st.container(border=True):
        _render_progress_bar("Système A — LLM seul", "3 / 12 (25 %)", 25.0)
        _render_progress_bar("Système B — RAG hybride", "6 / 12 (50 %)", 50.0)
        _render_progress_bar("Système C — RAG + Graphe + Règles", "12 / 12 (100 %)", 100.0)
    st.markdown(
        """
| Système | Score global | Multi-sauts | Citations valides | Sécurité |
| :--- | :---: | :---: | :---: | :--- |
| LLM seul | 3 / 12 | 2 / 6 | 0 / 0 | 1 hallucination · Refus 0/3 |
| RAG hybride | 6 / 12 | 2 / 6 | 37 / 37 | 0 hallucination · Refus 1/3 |
| **Neuro-Symbolique** | **12 / 12** | **6 / 6** | **40 / 40** | **0 hallucination · Refus 3/3** |
        """
    )
    st.markdown("#### Indicateurs d'intégration (semaine 5)")
    st.caption("`data/eval_week5.json`")
    with st.container(border=True):
        _render_progress_bar("KPI 1 — Validité des citations", "117 / 117 (100 %)", 100.0)
        _render_progress_bar("KPI 2 — Résolution conflits et versions", "3 / 3 (100 %)", 100.0)
        _render_progress_bar("KPI 3 — Complétude des traces", "12 / 12 (100 %)", 100.0)
        _render_progress_bar("KPI 4 — Appels d'outils réels", "3 / 3 (100 %)", 100.0)

    st.markdown("#### Limites honnêtes")
    with st.container(border=True):
        st.markdown(
            """
- **Couverture clinique partielle :** 14/40 DCI disposent d'un RCP national ANPP ; 25/40 reposent sur EMA/DailyMed (anglais) ; 1/40 (*néfopam*) ne possède que la Nomenclature MIPH (refus clinique assumé).
- **Périmètre fermé :** les molécules hors des 40 DCI (ex. *warfarine*, *insuline*) sont refusées de manière déterministe.
- **Dépendance réseau externe :** la synthèse LLM (Groq) et OpenFDA requièrent un accès réseau, atténué par les caches locaux et le repli déterministe (`use_llm=False`).
- **Échantillons réduits :** 12 questions par évaluation ; ces scores ne garantissent pas le même résultat sur d'autres questions.
            """
        )

    st.markdown("#### Modules intégrés")
    badges = "".join(
        f'<span class="ph-badge ph-badge-{"ok" if s == "loaded" else "warn"}"><span class="ph-dot"></span>'
        f"{html.escape(str(m))} : {html.escape(str(s))}</span>"
        for m, s in get_integration_status().items()
    )
    st.markdown(f'<div class="ph-badge-row">{badges}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Vue 5 : Sources
# ---------------------------------------------------------------------------
def _render_sources() -> None:
    _hero("Sources", "Hiérarchie des preuves", "Couverture des 40 DCI par niveau d'autorité.")
    with st.container(border=True):
        _render_progress_bar("Tier 1 — ANPP (notices officielles algériennes)", "14 / 40 DCI (35 %)", 35.0)
        _render_progress_bar("Tier 2 — Nomenclature MIPH (Août 2026)", "40 / 40 DCI (100 %)", 100.0)
        _render_progress_bar("Tier 3 — ANSM · EMA · FDA DailyMed", "25 / 40 DCI avec RCP (62,5 %)", 62.5)
        _render_progress_bar("Tier 4 — Pharm'Net · Dzair-Pharma (portails Algérie)", "39 / 40 DCI (97,5 %)", 97.5)
    st.markdown(
        """
| Niveau | Source | Version / Collecte | Rôle dans le raisonnement |
| :---: | :--- | :--- | :--- |
| **Tier 1** | **ANPP (Algérie)** | Collecté 2026-11-13 | Autorité clinique nationale prioritaire (indications, contre-indications, posologie) |
| **Tier 2** | **Nomenclature MIPH** | Version 2026-08-31 · Collecté 2026-11-13 | Marques, formes, dosages, équivalents enregistrés (`CONTIENT`, `EQUIVALENT_DE`) |
| **Tier 3** | **ANSM · EMA · FDA DailyMed** | Versions 2024–2026 · Collecté 2026-11-13/14 | Interactions officielles (`LEVEL_RANK`) et RCP de référence en l'absence d'ANPP |
| **Tier 4** | **Pharm'Net · Dzair-Pharma (Portails Algérie)** | Collecté 2026-11-13 | Portails pharmaceutiques secondaires : identification commerciale, fiches d'enregistrement et prix PPA (interactions exclues) |
| **Complément** | **OpenFDA Drug Label (`tools_clinical.py`)** | Temps réel / cache local | Vérification ponctuelle (`effective_time`, `boxed_warning`) avec repli explicite |
        """
    )
    st.markdown("#### Règle de sécurité clinique")
    st.info(SAFETY_NOTICE)


# ---------------------------------------------------------------------------
# Rendu principal
# ---------------------------------------------------------------------------
_render_sidebar()
active_view = st.session_state["active_tab"]
palette = _inject_theme_css("dark" if st.session_state["dark_mode"] else "light", active_view)

if active_view == "Accueil":
    _render_accueil()
elif active_view == "Assistant":
    _render_assistant(palette)
elif active_view == "Comparaison":
    _render_comparaison(palette)
elif active_view == "Évaluation":
    _render_evaluation()
else:
    _render_sources()
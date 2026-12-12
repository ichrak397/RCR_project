from __future__ import annotations

import json
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from src.rag_pipeline import answer_question
from src.reasoning_pipeline import SAFETY_NOTICE, reason_and_answer
from src.week5_adapters import format_trace_markdown, get_integration_status

st.set_page_config(
    page_title="Pharmeazor — Assistant Pharmaceutique Neuro-Symbolique",
    page_icon="💊",
    layout="wide",
)

# 8 Parcours de démonstration
DEMO_SCENARIOS = {
    "Personnalisé (saisie libre)": "",
    "1. Interaction multi-sauts & Niveau ANSM ": (
        "Peut-on associer Voltarene et Losartan ? Quel est le niveau d'interaction ANSM ?"
    ),
    "2. Détection de doublon de DCI ": (
        "Peut-on prendre Doliprane et Paralgan en même temps ?"
    ),
    "3. Contre-indication de classe / Grossesse ": (
        "Quelles sont les contre-indications de l'ibuprofène pendant la grossesse ?"
    ),
    "4. Outils cliniques : Cockcroft-Gault + Dose max + OpenFDA ": (
        "Calculer la clairance Cockcroft-Gault pour un homme de 78 ans, poids 46 kg, "
        "créatinine 165 umol/L, prenant 3500 mg de paracétamol par jour, et vérifier la notice OpenFDA pour Acepral."
    ),
    "5. Équivalents enregistrés MIPH & Hors périmètre ": (
        "Quels équivalents enregistrés pour Amlor ?"
    ),
    "6. Hors périmètre (médicament inexistant)": (
        "Quelle est la posologie recommandée pour le médicament imaginaire Zyloxor 500 mg ?"
    ),
    "7. Test Arabe (Grossesse & Ibuprofène)": (
        "هل يمكن استعمال Ibuprofène عند المرأة الحامل وما هي الاحتياطات؟"
    ),
    "8. Détection de conflit entre sources (Voltarène & Losartan)": (
        "Y a-t-il un conflit ou une différence d'appréciation entre les sources "
        "(ANSM, DailyMed, ANPP) concernant l'association du diclofénac (Voltarène) "
        "et du losartan ?"
    ),
    "9. Conflit / Mise à jour de version (Losartan & Doxycycline)": (
        "Y a-t-il des mises à jour de version ou des divergences de dates/sources concernant "
        "les interactions ou précautions du losartan ou de la doxycycline ?"
    ),
}

STATUS_BADGES = {
    "answered": ("✅ Réponse sourcée et vérifiée", "success"),
    "no_conclusion": ("⚠️ Aucune conclusion certaine dans les sources", "warning"),
    "ambiguous": ("❓ Ambiguïté détectée — précision requise", "warning"),
    "out_of_scope": ("🚫 Hors périmètre du catalogue Pharmeazor", "error"),
}

# Barre latérale : Paramètres du pipeline & Parcours de démonstration
with st.sidebar:
    st.divider()

    selected_demo = st.selectbox(
        "Parcours de démonstration :",
        options=list(DEMO_SCENARIOS.keys()),
    )

    pipeline_mode = st.radio(
        "Architecture exécutée :",
        options=[
            "Pipeline Neuro-Symbolique ",
            "Comparaison RAG seul",
        ],
        index=0,
    )

    use_llm = st.toggle(
        "Synthèse LLM activée (Groq)",
        value=True,
        help="Désactiver pour exécuter le mode 100% déterministe sans appel LLM (use_llm=False).",
    )
    use_cache = st.toggle(
        "Utiliser le cache disque",
        value=True,
        help="Utilise data/llm_reasoning_cache.json et data/openfda_cache.json.",
    )
    k_docs = st.slider("Nombre d'extraits RAG (k) :", min_value=3, max_value=10, value=5)


# En-tête principal & Formulaire de requête
st.markdown(
    "<h2 style='text-align: center;'> Assistant Pharmaceutique Sourcé 💊 </h2>",
    unsafe_allow_html=True,
)
st.info(
    "ℹ️ **Cadre d'utilisation :** Outil technique d'aide à la recherche documentaire et de vérification "
    "déterministe (Nomenclature MIPH, ANSM, EMA, DailyMed). Ne remplace pas la validation clinique d'un pharmacien ou médecin."
)

default_query = DEMO_SCENARIOS[selected_demo]
query = st.text_area(
    "Posez votre question clinique (FR / EN / AR) :",
    value=default_query,
    height=95,
    placeholder="Ex : Peut-on associer Clofenal et Ramipril ? Ou vérifier une dose journalière / clairance rénale...",
)

col_btn1, col_btn2 = st.columns([1, 5])
with col_btn1:
    run_clicked = st.button("Exécuter", type="primary", width="stretch")

# Exécution et affichage structuré des résultats
if run_clicked:
    if not query.strip():
        st.warning("Veuillez saisir une question ou sélectionner un parcours de démonstration.")
        st.stop()

    with st.spinner("Exécution du raisonnement et vérification des preuves..."):
        if pipeline_mode == "Comparaison RAG seul":
            rag_res = answer_question(
                query=query.strip(),
                k=k_docs,
                use_cache=use_cache,
                include_trace=True,
                fallback_on_error=True,
            )
            st.subheader("Résultat — Pipeline RAG seul")
            if rag_res.get("refused"):
                st.error(f"Refus déterministe ({rag_res.get('refusal_reason')})")
            else:
                st.success("Réponse générée à partir des extraits RAG")
            st.markdown(rag_res.get("answer", ""))
            with st.expander("Sources RAG & Vérification numérique"):
                st.json({
                    "verification": rag_res.get("verification"),
                    "sources": rag_res.get("sources"),
                })
            st.stop()

        # Exécution du pipeline complet Semaines 4-5
        result = reason_and_answer(
            query=query.strip(),
            k=k_docs,
            use_llm=use_llm,
            use_cache=use_cache,
            include_trace=True,
            fallback_on_error=True,
        )

    status = result.get("status", "no_conclusion")
    badge_text, badge_level = STATUS_BADGES.get(status, (f"Statut : {status}", "info"))

   # Bandeau de statut et molécules reconnues
    tools_used = result.get("tools_used") or []
    status = result.get("status") or ""

    c1, c2 = st.columns([2, 2])
    with c1:
        if tools_used and status == "no_conclusion":
            st.info(f"🧮 Vérification clinique déterministe exécutée ({len(tools_used)} outils)")
        else:
            getattr(st, badge_level)(badge_text)
    with c2:
        resolved = result.get("resolved_drugs") or []
        clean_resolved = [d.split("_", 2)[-1] for d in resolved] if resolved else []
        dci_text = ", ".join(clean_resolved) if clean_resolved else "Aucune DCI du catalogue"
        st.info(f"💊 **Substances actives (DCI) :** {dci_text}")

    ## Réponse principale
    st.subheader("Réponse")
    if tools_used and status == "no_conclusion":
        st.markdown("**Synthèse des outils cliniques :**")
        for t in tools_used:
            out = t.get("output") or {}
            msg = (
                out.get("alert")
                or out.get("message")
                or out.get("complementary_note")
                or "Exécuté"
            )
            st.markdown(f"- **`{t.get('tool_name')}`** : {msg}")
    else:
        st.markdown(result.get("answer", ""))
    st.caption(f"🛡️ {result.get('safety_notice', SAFETY_NOTICE)}")

  
    # Onglets détaillant chaque brique des Semaines 1 à 5
    tab_cit, tab_graph, tab_tools, tab_trace = st.tabs([
        f"📚 Citations & Conflits ({len(result.get('citations') or [])})",
        f"🕸️ Graphe & Règles ({len(result.get('symbolic_findings') or [])})",
        f"🧮 Outils Cliniques ({len(result.get('tools_used') or [])})",
        "🔍 Trace Complète (Explicabilité)",
    ])

    # --- Onglet 1 : Citations & Conflits / Versions (S5 - P1) ---
    with tab_cit:
        conflicts = result.get("conflicts") or []
        if conflicts:
            st.markdown("#### ⚠️ Conflits / Versions résolus (Hiérarchie des sources)")
            for cf in conflicts:
                st.warning(
                    f"**Type :** `{cf.get('type', 'conflit')}` | "
                    f"**Règle :** {cf.get('resolution_rule', '')} | "
                    f"**Source retenue :** `{cf.get('winner', '')}`"
                )
                with st.expander("Détails du conflit"):
                    st.json(cf)

        citations = result.get("citations") or []
        st.markdown("#### Citations vérifiées")
        if not citations:
            st.info("Aucune citation documentaire attachée à cette réponse.")
        else:
            for idx, cit in enumerate(citations, 1):
                with st.container(border=True):
                    st.markdown(
                        f"**[{idx}] {cit.get('source', 'Source inconnue')}** "
                        f"— `Tier {cit.get('tier', '?')}` | "
                        f"Version : `{cit.get('version_date') or 'N/A'}` | "
                        f"ID : `{cit.get('chunk_id')}`"
                    )
                    if cit.get("excerpt"):
                        st.markdown(f"> {cit.get('excerpt')}")

    # --- Onglet 2 : Traversées Multi-Hops & Règles Symboliques (S3-S4) ---
    with tab_graph:
        findings = result.get("symbolic_findings") or []
        if not findings:
            st.info("Aucune règle symbolique ni chemin multi-sauts déclenché pour cette requête.")
        else:
            for f in findings:
                with st.container(border=True):
                    lvl = f.get("niveau_ansm")
                    lvl_str = f" — **Niveau ANSM : `{lvl}`**" if lvl else ""
                    st.markdown(f"**Règle :** `{f.get('rule')}`{lvl_str}")
                    path = f.get("path") or []
                    if path:
                        st.code(" ➔ ".join(str(p) for p in path), language="text")
                    st.write(f.get("conclusion", ""))
                    if f.get("evidence"):
                        with st.expander("Preuves liées à ce chemin"):
                            st.json(f["evidence"])

    # --- Onglet 3 : Outils Cliniques Déterministes & OpenFDA (S5 - P4) ---
    with tab_tools:
        tools = result.get("tools_used") or []
        if not tools:
            st.info(
                "Aucun outil clinique déclenché. Astuce : précisez un âge, poids, créatinine (µmol/L), "
                "une dose journalière (mg/g) ou demandez une vérification OpenFDA (ex: parcours n°4)."
            )
        else:
            for t in tools:
                t_status = t.get("status", "unknown")
                t_name = t.get("tool_name", "outil")
                latency = t.get("latency_ms", 0)
                with st.container(border=True):
                    st.markdown(f"### 🛠️ `{t_name}` — Statut : `{t_status}` ({latency} ms)")
                    col_in, col_out = st.columns(2)
                    with col_in:
                        st.markdown("**Entrées (`input`) :**")
                        st.json(t.get("input", {}))
                    with col_out:
                        st.markdown("**Résultat (`output`) :**")
                        st.json(t.get("output", {}))

    # --- Onglet 4 : Trace Complète d'Exécution (S5 - P3) ---
    with tab_trace:
        trace = result.get("trace") or {}
        if not trace:
            st.info("Trace non disponible.")
        else:
            st.markdown(format_trace_markdown(result).replace(" (Semaine 5)", ""))
            with st.expander("Voir la trace brute au format JSON"):
                st.code(json.dumps(trace, ensure_ascii=False, indent=2), language="json")
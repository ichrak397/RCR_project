"""
rag_pipeline.py
End-to-end RAG pipeline for Pharmeazor:
Hybrid RRF Retrieval (hybrid_search_v2) + Groq LLM Generation with strict citations.
"""

import json
import os
import urllib.request
from pathlib import Path

try:
    from src.hybrid_search_v2 import search as hybrid_search
except ImportError:
    from hybrid_search_v2 import search as hybrid_search

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_NAME = "openai/gpt-oss-120b"

SYSTEM_PROMPT = """Tu es Pharmeazor, un assistant d'information pharmaceutique rigoureux.
Règles strictes :
1. Réponds UNIQUEMENT à partir des extraits fournis dans le CONTEXTE. N'invente jamais de dose, de contre-indication ou d'interaction absente du contexte.
2. Si l'information demandée n'est pas présente dans le contexte, dis-le clairement ("L'information demandée ne figure pas dans les sources récupérées.").
3. Réponds en français clair et structuré, même si les extraits sources sont en anglais (traduis fidèlement sans extrapoler).
4. Cite systématiquement tes sources entre crochets après chaque fait important au format : [Source | Section | chunk_id].
"""


def _load_dotenv():
    env_path = Path(".env")
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _format_context(chunks: list[dict]) -> str:
    blocks = []
    for i, c in enumerate(chunks, 1):
        blocks.append(
            f"--- Extrait {i} ---\n"
            f"chunk_id: {c.get('chunk_id')}\n"
            f"source: {c.get('source_name')}\n"
            f"drug: {c.get('drug')}\n"
            f"section: {c.get('section')}\n"
            f"texte: {c.get('text')}\n"
        )
    return "\n".join(blocks)


def answer_question(query: str, k: int = 5) -> dict:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise EnvironmentError("GROQ_API_KEY manquante dans .env")

    chunks = hybrid_search(query, k=k)
    if not chunks:
        return {
            "query": query,
            "answer": "Aucun document pertinent n'a été trouvé dans le corpus.",
            "sources": [],
        }

    context = _format_context(chunks)
    payload = {
        "model": MODEL_NAME,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"CONTEXTE :\n{context}\n\nQUESTION :\n{query}"},
        ],
    }

    req = urllib.request.Request(
        GROQ_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Pharmeazor-RAG/1.0",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    answer = data["choices"][0]["message"]["content"]
    return {
        "query": query,
        "answer": answer,
        "sources": [
            {
                "chunk_id": c.get("chunk_id"),
                "source_name": c.get("source_name"),
                "section": c.get("section"),
                "drug": c.get("drug"),
            }
            for c in chunks
        ],
    }


if __name__ == "__main__":
    test_questions = [
        "Quels sont les effets indésirables les plus fréquents de la ciprofloxacine ?",
        "Quel délai doit être respecté entre l'administration du ramipril et un inhibiteur de la néprilysine comme le sacubitril ?",
        "Quelle contre-indication liée à la grossesse est mentionnée dans la rubrique 4.3 du RCP ANPP de l'ibuprofène ?",
    ]

    for q in test_questions:
        print("\n" + "=" * 80)
        print("QUESTION :", q)
        res = answer_question(q, k=5)
        print("\nRÉPONSE :\n", res["answer"])
        print("\nTOP SOURCES :")
        for s in res["sources"]:
            print(f"  - {s['chunk_id']} ({s['source_name']} | {s['section']})")

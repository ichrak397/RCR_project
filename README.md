# Pharmeazor — Medication Knowledge Base

Project 2 of the RCR module — M1-AI.

## Overview

Pharmeazor is a document-based assistant project intended primarily for pharmacists and
healthcare students. It is designed to retrieve reliable information about medicines marketed
or registered in Algeria, compare multiple sources, and provide answers with verifiable citations.

The project covers:

- medicine identification, including brand name, INN and ATC code;
- indications, contraindications, dosages, adverse effects and interactions;
- finding Algerian equivalents with the same INN, dosage and pharmaceutical form;
- detecting disagreements between sources and presenting their provenance.

The project is currently at the stage of building its document base and defining its baseline.
The data, mission and test questions are available; document ingestion, RAG search and answer
generation still need to be implemented in `src/`.

## Sources and Data

Documents are organized by authority level and origin:

- `data/raw/official/`: Algerian official documents, including ANPP and the national formulary;
- `data/raw/foreign/`: foreign institutional references, such as ANSM, DailyMed and EMA;
- `data/raw/portals/`: Algerian professional portals, including Pharm'Net, MEDAlgérie and
  dzair-pharma;
- `data/clean/`: cleaned text versions intended for extraction and search.

The current catalogue describes 40 medicines across analgesics and anti-inflammatory drugs,
antibiotics and antihypertensives. Provenance metadata, URLs, source levels and terms of use
are stored in `docs/Provenance.csv`. Official-source records are generated in the shared
JSONL format by `src/make_official_records.py`; their coverage is reported in
`docs/official_coverage.md`.

The repository contains 14 cleaned ANPP RCPs and the August 2026 MIPH nomenclature export.
Coverage is partial: the coverage note distinguishes medicines present in the nomenclature
from medicines with a collected tier-1 ANPP RCP. Extracted adverse-effects tables are flagged
for manual verification because PDF text extraction may lose their original column layout.

## Planned Workflow

The target system should:

1. load and clean documents;
2. extract relevant passages and their metadata;
3. search for passages relevant to a question;
4. compare information from multiple sources;
5. flag contradictions and prioritize official sources;
6. generate a concise answer with precise references.

The planned model is `openai/gpt-oss-120b` through Groq. The Week 1 baseline uses Gemini alone,
without documents, to measure errors before adding the RAG system.

## Repository Structure

```text
data/
├── raw/       # Collected documents organized by origin
└── clean/     # Cleaned documents
docs/
├── mission.md          # Objectives, limitations and response rules
├── drugs.csv           # Catalogue of 40 medicines
├── Provenance.csv      # Sources and terms of use
├── official_coverage.md # Official-source coverage and extraction notes
└── test_questions.md   # Baseline questions and expected answers
src/                    # Collection, extraction, search and generation (to be developed)
tests/                  # Automated tests and saved answers (to be developed)
```

## Safety and Limitations

Pharmeazor is a documentation research aid, not a diagnostic or prescribing tool. It must not
recommend personalized treatment, invent a dosage, or present medical information without a
verifiable source. When information is missing or contradictory, the system must state this
clearly and avoid unsupported conclusions.

Answers must remain grounded in the retrieved documents. Official sources take priority; forums
and blogs are excluded. API keys must never be committed to the repository and must be provided
through a local `.env` file.

## Documentation

- [Mission and detailed rules](docs/mission.md)
- [Medicine catalogue](docs/drugs.csv)
- [Source provenance](docs/Provenance.csv)
- [Test questions](docs/test_questions.md)

## Team

| Role | Name |
|------|-----|
| Leader | ... |
| Official sources | ... |
| Foreign sources | ... |
| Catalogue, portals and questions | ... |
| Baseline LLM | ... |
# Chunk Format — Pharmeazor

## 1. Purpose

This document defines the common data format used by all team members in the Pharmeazor project.

The goal is to ensure compatibility between:
- Document processing and section extraction.
- Text chunking.
- Embedding generation.
- BM25 keyword search.
- Semantic search using vector similarity.

All team members must follow this format.

## 2. Chunk Structure

Each chunk must be represented as one JSON object.

The final dataset must be stored in JSONL format (one JSON object per line).

### Required fields

| Field | Type | Description |
|---|---|---|
| `chunk_id` | string | Unique identifier for each chunk |
| `drug` | string | Medicine name |
| `text` | string | Text content of the chunk |
| `source_name` | string | Name of the source |
| `tier` | integer | Source reliability level (1–4) |
| `url` | string | Original source URL |
| `file` | string | Original file name |
| `section` | string | Section name (e.g. Indications, Posologie) |
| `language` | string | Text language: `fr` or `en` |
| `version_date` | string or null | Document version/publication date, if available |
| `collected` | string | Date when the document was collected |

### Optional fields

| Field | Type | Description |
| :--- | :--- | :--- |
| `population` | `string` | Target population when relevant (e.g. `pediatric`) |

### Source Reliability Levels (`tier`)

| Tier | Description | Examples |
|:---:|---|---|
| **1** | Official Algerian RCPs and patient leaflets | ANPP RCP / Notices |
| **2** | Official Algerian registered medicines list | Nomenclature officielle (MIP) |
| **3** | Foreign institutional references | ANSM Thesaurus, EMA, DailyMed |
| **4** | Algerian professional portals (non-official) | Pharm'Net, MEDAlgérie, dzair-pharma |
## 3. Example Chunk

```json
{
  "chunk_id": "paracetamol_ansm_posologie_001",
  "drug": "Paracetamol",
  "text": "The recommended dosage depends on the patient's age and weight...",
  "source_name": "ANSM",
  "tier": 3,
  "url": "https://example.com/document",
  "file": "paracetamol_notice.txt",
  "section": "Posologie",
  "language": "en",
  "version_date": null,
  "collected": "2026-11-16"
}
```

The example is illustrative. Real chunks must use their actual source metadata and text.
**Important:**
- `tier` must follow the source reliability levels defined above.
- `version_date` must be `null` if the original document does not provide a version or update date.
- `collected` represents the date when the document was collected.
- The `text` field must preserve the original document language.

## 4. Chunking Rules

- Split documents by sections whenever possible.
- Long sections should be divided into smaller chunks.
- Target chunk size: approximately 200–300 words.
- Use approximately 20% overlap between consecutive chunks.
- Keep each chunk associated with its original section.
- Do not remove source information or modify medical facts.
- Avoid mixing unrelated sections in one chunk.
- Preserve the original language of the text.

## 5. Language and Embedding Rules

The project uses a multilingual embedding model.

For the E5 model:
- Documents must use the prefix `passage: ` before embedding.
- User questions must use the prefix `query: ` before embedding.

Example:

```python
document = "passage: The recommended dosage..."
question = "query: Quelle est la posologie ?"
```

The same embedding model must be used for documents and queries.

Embeddings must be normalized before similarity search.

## 6. Search Interface

Both BM25 and semantic search must use the same function signature:

```python
search(query: str, k: int = 5) -> list[dict]
```

Each search method must return the top `k` matching chunks.

Each returned result must contain:
- All chunk fields and metadata.
- A `score` field representing the search score.

Results must be ordered from the most relevant to the least relevant.

Note: BM25 scores and semantic similarity scores are different measures and should not be compared directly.

## 7. Embedding Files

The embedding data will be shared using:

- `data/embeddings.npy`: NumPy array with dtype `float32`, shape `(N, d)`.
- `data/embeddings_ids.json`: list of chunk IDs in exactly the same order as the embedding rows.

The order of IDs must match the corresponding rows in `embeddings.npy`.

## 8. Validation Rules

Before integrating chunks into the vector database, verify that:

- All required fields are present.
- Every `chunk_id` is unique.
- `tier` is an integer between 1 and 4.
- `language` is either `fr` or `en`.
- `text` is not empty.
- Dates follow the agreed date format when available.
- Optional metadata is preserved when present.

## 9. Shared Workflow

1. Persons 2 and 3 provide extracted document sections and their source metadata.
2. Person 1 provides the shared section-splitting and validation tools.
3. Person 5 divides long sections into chunks and generates embeddings.
4. Person 1 integrates the chunks and embeddings into the vector database.
5. BM25 and semantic search are tested using the same questions and evaluation data.

All team members must respect this format to ensure successful integration.
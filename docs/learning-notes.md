# Learning notes: PDF indexing and retrieval

> Reference guide / learning evidence. Start at the [wiki home](README.md); current task status lives in the [progress tracker](progress.md).

## Pipeline built

The current exercise loads `policies/security_policy.pdf` with pypdf and returns
one LangChain Document per nonempty page. Each Document retains its source path
and zero-based page index. The demonstrated PDF produced three page Documents.

RecursiveCharacterTextSplitter splits each page with a maximum chunk size of
250 characters and a target overlap of 40 characters. The observed output was
seven chunks. Splitting Documents preserves source/page metadata. Overlap helps
retain context across boundaries; its exact size depends on text separators.

HuggingFaceEmbeddings runs the embedding model selected by `EMBEDDING_MODEL`.
The configured MiniLM model produced one 384-dimensional vector per chunk.
`embed_documents()` accepts chunk text strings; `embed_query()` accepts one search
question. Both use the same embedding model so their vectors can be compared.
Embeddings represent text numerically; they do not answer the question.

Qdrant stores vectors in `company_policies`, configured for 384 dimensions and
cosine similarity. Each point has an ID, vector and payload containing `text`,
`source`, `page` and `chunk_index`. Retrieval prints page indices plus one for
human-readable citations. A source/page label supports tracing an answer to a
document, but does not itself establish that an answer is supported or authorized.

## Deterministic IDs and repeated indexing

Point IDs use UUID5 with the relative source path, page index, chunk index and
chunk text. The same unchanged input produces the same IDs, including across
computers with different project directories. Qdrant upsert replaces a point
with an existing ID instead of inserting another copy. Upsert runs once after
all points have been built.

The user ran indexing twice; both runs reported exactly seven points. This
demonstrates repeat indexing without duplicates for this unchanged PDF and
splitter configuration. Changed text or chunk boundaries can generate new IDs;
stale-point removal is not implemented. Same-dimensional models are not
interchangeable: changing the embedding model requires a deliberate reindexing
strategy, even if the vector length stays the same.

## Manual retrieval results

These observations come from the terminal outputs shared by the user. The search
returned up to three matches per question from the seven stored chunks.

| Question | Top score | Displayed page | Top result |
| --- | --- | --- | --- |
| Minimum password length? | 0.6741 | 1 | Passwords must contain at least 14 characters. |
| How quickly must I report a security incident? | 0.4074 | 2 | Report to the IT helpdesk within one hour of discovery. |
| Can employees use public computers for internal access? | 0.5800 | 2 | Public computers are prohibited for internal access. |
| Which employee records can HR access? | 0.7488 | 3 | HR may access all employee leave records. |

The answer-bearing chunk ranked first for each of four manual questions. This
is a small manual check, not a general retrieval-quality guarantee. Lower-ranked
results included unrelated passages and repeated document headers. Asking for
three results does not guarantee three relevant passages. Similarity scores are
not confidence percentages, and no universal relevance threshold was established.

Potential improvement: inspect header/footer handling before changing chunk
sizes. Preserve the current baseline so changes can be compared on the same
questions. Only one PDF has been indexed in this exercise so far. Qwen answer
generation has not been added.

## Inspecting a stored vector

The user's dashboard and retrieval commands reached Qdrant successfully. During
this review, the assistant attempted a read-only request to
`http://localhost:6333/dashboard`, but the sandbox returned `Operation not
permitted`. No dashboard visual inspection or live vector inspection was
completed by the assistant, and no Qdrant data was changed.

A read-only helper is available:

```sh
uv run python scripts/inspect_qdrant.py
```

It reads collection configuration, the exact point count, and one point with its
stored vector and payload. The user ran the corrected helper successfully and
shared these results on 2026-12-13:

| Field | Observed value |
| --- | --- |
| Collection / exact point count | `company_policies` / 7 |
| Configured / stored vector dimensions | 384 / 384 |
| Distance | Cosine |
| Point ID | `3f69bfb6-fffb-5e94-809f-8ddbe3d394b6` |
| All vector values finite | True |
| Vector norm | 1.000000 |
| Payload fields | `chunk_index`, `page`, `source`, `text` |
| Source | `policies/security_policy.pdf` |
| Page index / displayed page | 2 / 3 |
| Chunk index | 4 |
| Stored text length | 203 characters |

The vector's first five values were `[-0.036607098, 0.029135274, -0.058861826,
-0.061099824, 0.05045222]`. Its norm agrees with normalized embeddings. This
confirms the inspected point's shape and stored metadata, not every point's
contents or semantic quality.

For the dashboard, open `company_policies`, select a point, and inspect its vector
and payload fields. Stored-vector inspection is now complete through the user's
local helper output; a visual dashboard review was not performed by the assistant.
A scroll result is one stored point; it is not necessarily the most relevant
result for a question.

## Offline embedding test

The embedding example changed from embedding one question to embedding PDF chunks,
so its old test expectation was obsolete. The updated test mocks PDF loading,
chunking and the HuggingFaceEmbeddings constructor. Two synthetic chunks produce
two mocked vectors. Assertions check that only the chunk text strings, in order,
are passed to `embed_documents()` and that those vectors are returned.
`embed_query()` must not be called by this document-embedding path.

The test does not load a real PDF, download weights, call a model service or
connect to Qdrant. Existing socket-blocking fixtures remain active. Fake vectors
have three dimensions for this unit test; they do not validate the real model's
384-dimensional output or numerical quality.

Verification on 2026-12-13:

```text
uv sync: Resolved 119 packages; Checked 97 packages
uv run pytest: 24 passed in 0.96s
uv run ruff check .: All checks passed!
uv run ruff format --check .: 16 files already formatted
```

The first inspection helper check used a permissive mock that incorrectly allowed
context-manager use. Running it against the real client exposed a TypeError:
QdrantClient does not support that protocol. The helper now uses `try/finally`
and explicitly calls `close()`. Regression tests use a mock constrained to the
installed QdrantClient API and cover both a stored point and an empty collection.
Only `get_collection`, `count`, `scroll` and `close` are called. A synthetic
384-dimensional unit vector checks the display, not the actual server contents.

## Official references

- [pypdf text extraction](https://pypdf.readthedocs.io/en/stable/user/extract-text.html)
- [Recursive text splitting](https://docs.langchain.com/oss/python/integrations/splitters/recursive_text_splitter)
- [Hugging Face embeddings](https://docs.langchain.com/oss/python/integrations/embeddings/huggingfacehub)
- [Qdrant upsert](https://api.qdrant.tech/api-reference/points/upsert-points)
- [Qdrant vector queries](https://api.qdrant.tech/api-reference/search/query-points)

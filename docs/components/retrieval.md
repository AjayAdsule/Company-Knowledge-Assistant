# Retrieval

> Find the nearest stored chunks for a validated policy question.

[Wiki home](../README.md) · [Project tracker](../progress.md)

## Purpose

The answer model needs relevant evidence rather than an entire company document collection.

## Source and responsibility

`src/company_rag/services/retrieval_service.py: retrieve_chunks(question)`

## Flow

```text
guard_question → local question embedding → Qdrant query_points(limit=3, with_payload=True) → scored points.
```

## Inputs, outputs and settings

Returns up to three matches with readable text and metadata. Similarity is not a confidence percentage or proof the answer exists.

## Try it

```text
uv run company-rag retrieve
```

Commands with model invocations are live and may incur provider charges. No
credentials or private data belong in examples or commits.

## Failure modes and boundaries

The module uses a fixed demo question. Lower-ranked results can be unrelated. Connection refused indicates local Qdrant availability, not a classifier rejection.

## Progress

Implemented; the correct top match was manually checked for four security questions. Three relevant results for every question are not demonstrated.

## Chat retrieval and evaluation

Direct retrieval uses DocumentRetrievalRequest with a required string question.
The service applies the existing question-length and whitespace validation.
Invalid request bodies return 422. Index compatibility failures return 503 with
a maintenance message. Advanced retrieval remains opt-in.

The Bruno document collection includes Multi-search, RRF search, and Answer from
chat requests. Set the existing chatId and token variables, then choose expansion
flags in the request body.

Comparison inputs live in evals/questions/. The compare-rag command accepts
arbitrary question-file paths and a JSON mapping from question IDs to expected
document IDs. The IDs must belong to the selected chat and have indexed chunks.
Run against an idle chat so observed ledger calls belong to the comparison.

```sh
uv run company-rag compare-rag --chat-id <chat-id> \
  --questions-file evals/questions/questions.json \
  --expected-sources-file /tmp/expected-sources.json
```

The expected-sources file has entries such as {"Q01": ["<resume-document-id>"]}.
Supply every question ID. evals/questions/expected-document-labels.json provides
portable document-category labels to resolve to the actual IDs in your chat. Keep private mappings outside version control.
Q01–Q03 expect the résumé. Q04–Q06 expect the employment letter, subject to
review of what that letter actually establishes. Q04 asks about acceptance,
which may require evidence beyond an offer being issued.

compare_retrieval checks the chat, owner, expected-source mapping, and indexed
document presence before calling any model. It runs both modes on each original
question. _measure_mode measures retrieval and answer latency, generates an
answer from the real chunks, and returns expected-source hit counts, citation
reference validity, insufficient-evidence status, and answer failure status.
A provider or citation failure is recorded for that mode. Storage failures stop
the comparison. summarize_chat_calls counts ledger rows for the same owner/chat
and time window and returns unknown token usage when any row lacks it.

The JSON report excludes questions, filenames, answers, and chunk text.
Expected-source hits measure document selection. Citation reference validity
checks source/page membership in evidence. Factual support still requires review
of the answer against that evidence. Model calls are observed ledger records,
and concurrent requests or telemetry failure can affect that count.

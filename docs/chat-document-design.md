# Chat ownership and uploaded document retrieval

## Purpose

Each upload belongs to one authenticated user and one chat. Retrieval takes a
chat ID and question, then returns stored passages from files attached to that
chat. This keeps one user's files out of another user's search and avoids
sending a list of document IDs from the client.

## PostgreSQL relationship

```text
users
  id (primary key)
   └── chats.owner_id (foreign key to users.id)
         └── uploaded_documents.chat_id (foreign key to chats.id)
             uploaded_documents.owner_id (foreign key to users.id)
```

`users` is the account table. `chats` stores the owner and chat identity.
`uploaded_documents` stores a stable file ID and links it to its owner and
chat. The document owner is retained for direct upload/job ownership checks;
the chat owner is independently checked before chat operations. PostgreSQL is
the authority for these relationships.

## How another user is blocked

Authentication resolves the bearer token to a server-side user ID. For upload,
the API checks that the submitted chat ID belongs to that user before saving
or queuing a file. For retrieval, the service checks the chat owner in
PostgreSQL before reading its document IDs or querying Qdrant. A missing chat
and another user's chat both return `404 Chat was not found`, so the response
does not disclose whether another user's chat exists.

The client-supplied chat ID selects a chat; it does not prove ownership. The
backend always combines it with the authenticated user ID for authorization.

## Upload and retrieval flow

1. `POST /chats` creates a chat for the authenticated user and returns its ID.
   `GET /chats` lists that user's chat IDs, titles, and creation times for a
   client chat switcher; the query is always filtered by the authenticated user.
   `GET /chats/{chat_id}/documents` lists original filenames and document IDs
   attached to an owned chat, so the client can label its files.
2. `POST /upload-document` accepts that `chat_id` with the PDF. The API checks
   ownership, saves the PDF, records its document/owner/chat relationship in
   PostgreSQL, and queues an indexing job.
3. The worker reads the stored PDF, splits and embeds it locally, then writes
   chunks to the shared Qdrant `uploaded_documents` collection. Every chunk
   stores `source` (document ID), page, text, chunk index, owner ID, and chat ID.
4. `POST /documents/{chat_id}/retrieve` checks the authenticated owner, reads
   document IDs attached to that chat from PostgreSQL, embeds the question
   locally, and searches Qdrant with owner, chat, and document ID filters.
5. The API returns the stored chunks directly. No answer model or classifier
   API call is made.

PostgreSQL handles accounts and ownership relationships. Qdrant handles vector
search and chunk text. One shared collection avoids creating a collection for
every user or chat; metadata filters scope each search.

## Relevance cutoff

`MINIMUM_CHUNK_SCORE` filters returned passages (default `0.35`). A point below
the configured score is omitted; if all points are omitted, `chunks` is empty.
This is a similarity heuristic, not a confidence score. Similarity values for
relevant and unrelated text can overlap, so the cutoff needs evaluation against
real examples and does not fully classify out-of-scope questions.

## Record a generic retrieval baseline

Create a JSON file with a small set of questions that apply to the files in a
single chat:

```json
[
  {"question_id": "Q01", "question": "Which programming languages are listed?"},
  {"question_id": "Q02", "question": "How many years of experience are shown?"}
]
```

Run the baseline command with that chat ID:

```bash
uv run company-rag baseline --chat-id <chat_id> --questions-file evals/questions/questions.json
```

The command searches only that chat's uploaded files and prints JSON containing
each question, elapsed time, and returned chunk IDs, source document IDs, pages,
and scores. The same question file can later compare a retrieval strategy with
the original search. It does not call an LLM or include retrieved chunk text.

## Migration and old records

`uv run alembic upgrade head` applies migrations through `0003_uploaded_filenames`.
They create the chat table, add a nullable `chat_id` column to existing upload
rows, and store the original filename for new uploads. The migrations preserve
prior data. New uploads must be associated with a valid
chat. Existing rows, local PDF files, and Qdrant vectors are not deleted. Old
rows without chat association are not returned by chat-scoped retrieval unless
someone deliberately assigns them to a chat and reindexes metadata.

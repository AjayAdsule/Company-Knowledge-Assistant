# Frontend and chat delivery

The application uses React 19, TypeScript, Vite and TanStack Query v5.
`frontend/src/main.tsx` installs the query provider. `types.ts` describes API
payloads, `api.ts` handles HTTP/authentication and stream decoding, `queries.ts`
owns server-state queries and mutations, and `App.tsx` coordinates UI state.
See [frontend rules](../frontend/AGENTS.md) and [local setup](../frontend/README.md).

## Data and authentication

Notebook, document and message query keys include the authenticated account ID;
document/message keys also include the chat ID. Writes use mutations without
automatic retries. Successful writes invalidate affected data. Queries have a
30-second stale time and do not refetch on window focus. Job queries poll every
1.5 seconds while active, stopping on completion, failure or request error.
Authentication still uses the existing email/Google API calls and localStorage
JWT session. Logout and HTTP 401 clear the query cache and abort answer delivery.

## Answer contract

`POST /documents/{chat_id}/answer` remains the JSON endpoint and accepts
`RRFSearchRequest` (all four `include_*` strategy flags default to `false`).
`POST /documents/{chat_id}/answer/stream` accepts `AnswerRequest` (subclass of
`RRFSearchRequest`) and returns `application/x-ndjson`. Both require bearer
authentication and chat ownership. The frontend sends
`{ "question": "What is our leave policy?" }`. On `/answer/stream`,
`include_rewrite` and `include_step_back` default to `true`;
`include_subquestions` and `include_hyde` remain `false`. Other optional backend
request fields retain their defaults: `max_variants=8`, `hits_per_search=10`,
`rrf_k=60`, `limit=10`.

Each stream line is a JSON event:

- `status`: `message` explains processing.
- `preview`: `text` contains the full provisional answer so far. Replace the
  previous preview rather than appending; partial JSON parsing can revise text.
  Display “Generating · not yet validated”; hide citations and copy actions.
- `complete`: `result` is the full `ChatAnswerResponse`: `chat_id`, `answer`,
  `citations` and `chunks`.
- `error`: safe `message` and integer `status`; terminates unsuccessful delivery.

Citations contain `source` and one-based `page`. Fused chunks contain `chunk_id`,
`text`, `source`, `page`, `score`, `rrf_score` and `matched_strategies`.
The Pydantic definitions in `schemas/retrieval.py` remain authoritative.
Before streaming starts, auth/ownership/input errors use normal HTTP responses.
After headers are sent, failures use error events within the HTTP 200 stream.

## Validation and cancellation

The controller checks ownership, then the stream service opens its own database
session and calls the existing RRF answer service. A status event is sent first.
The model streams structured JSON. Only its incrementally decoded `answer`
field is exposed as provisional text; raw JSON, reasoning and citations are not
shown. At stream end, require complete JSON, validate the Answer schema and
check citation source/page pairs against retrieved chunks. These checks do not
prove the truth of every claim. Empty citations retain the existing insufficient-
context fallback, which replaces any provisional claims in the final result.
Only after validation does the service attempt history persistence and schedule
LTM. `complete` replaces the preview with the final answer and citations. An
error removes the preview; invalid answers never reach history persistence.
The JSON `/answer` route retains its non-streaming behavior.
Existing best-effort history persistence is retained; a completed answer does
not guarantee that history writes succeeded. LTM is scheduled in background as
with the JSON route.

The browser decodes UTF-8 incrementally, handles split NDJSON lines, and requires
a complete event. Pending messages are local presentation state; completion
updates the query cache and refreshes saved history. Failures restore the draft
and refresh history without automatically resending. Navigation, logout and the
Stop receiving button abort delivery. A running synchronous model call may still
finish and save the turn; reopen the notebook to refresh before resending.
The async HTTP generator uses a bounded queue (16 events) and a worker-owned
database session. Disconnect signals stop publication and are checked before
history persistence; a disconnect racing with persistence may still save a valid
turn. There is no server cancellation endpoint, reconnect replay, heartbeat or durable
idempotency key in this slice. Proxies need a generation-appropriate read timeout
and must honor disabled response buffering.

## Function walkthrough

- `useWorkspace(owner, chat)` selects the three account/chat-scoped read queries;
  missing IDs disable requests. It returns query data/loading/errors to the UI.
- `useWorkspaceMutations()` exposes create, rename, upload and answer mutations;
  arguments go to the API client and failures reject without automatic retries.
- `useIndexingJob(owner, job)` polls an enabled job and stops for terminal states
  or read errors. For example, completed indexing refreshes that chat's Sources.
- `streamAnswer(chatId, body, signal, onProgress)` sends an authorized POST,
  decodes lines, reports progress, checks the final envelope and returns the full
  answer. Its `consume` helper handles each event; failures/EOF reject and the
  reader is released. Cancellation uses the caller's abort signal.
- `stream_answer_documents_in_chat` validates ownership before returning the
  streaming response. Missing chats return 404; generation stays in the service.
- `stream_chat_answer` accepts owner/chat/request and the LTM scheduler, yields
  initial status, starts the worker and relays queued envelopes until complete or
  error. Its finally block signals cancellation. `publish` provides backpressure
  and polls for disconnection; `run_answer` owns the DB session and maps failures
  to safe events. Nested `preview` suppresses duplicate snapshots; `validated`
  checks delivery is still open before persistence and reports validation success.
- `invoke_model` accepts an optional `on_stream` callback. Without it the existing
  invocation is unchanged; with it, it aggregates LangChain chunks and calls the
  callback for each update. Existing safe telemetry captures timing, usage and
  failures without storing text. Callback/model failures propagate.
- `generate_answer_from_chunks` accepts optional `on_answer_preview`. Streaming
  uses structured output with raw content retained internally. `report_preview`
  extracts just the partial answer string; incomplete JSON waits for more bytes.
  Complete raw JSON must pass strict parsing and the existing schema/citation
  checks. Invalid output raises; uncited answers become insufficient-context.
- `answer_chat_documents_with_rrf` forwards the optional preview callback and
  calls `on_validation` only after validation succeeds, before history writes.
  Its retrieval, memory and final payload remain the same. For example, an answer
  citing a non-retrieved page ends in error without saving that provisional turn.
- `restoreSession` now restores identity only; `finishSignIn` resets navigation,
  and enabled queries load server data. Existing authentication failures still
  clear the session and show an error.
- `openNotebook` and `returnHome` cancel delivery and change navigation; query keys
  choose the data. `createNotebook`/`renameNotebook` call mutations and refresh the
  list, guarding late responses after account/navigation changes.
- `submitQuestion` builds a pending user message, starts a cancellable mutation,
  and updates pending text on progress. Success stores the full displayed turn
  then refreshes history; failure restores the draft and reports the error.
- `cancelAnswer` aborts the reader and clears pending presentation state.
  `logout` also clears the session, jobs and cache; `handleRequestError` invokes
  that cleanup on 401, otherwise showing the error.
- `uploadPdf` validates a PDF, uploads through a mutation, then starts the job
  query. The completion effect invalidates sources; failures show a status and
  release the busy state. Only one upload is tracked at a time.

Current verification and pending acceptance are tracked only in
[progress](progress.md).

## Client-side routes

React Router's `BrowserRouter` uses browser history. `/` is notebook home;
`/notebooks/:chatId/chat`, `/notebooks/:chatId/sources`, and
`/notebooks/:chatId/studio` select a notebook tab. `/notebooks/:chatId` defaults
to Chat. Route matching rejects unknown paths/tabs with a not-found view.
Unauthenticated visitors see sign-in at the requested URL and continue there
when authentication succeeds. A notebook is resolved from the authenticated
account's notebook list; unavailable IDs show an unavailable/not-found view.
Backend ownership checks remain authoritative. Back/forward changes the active
view and cancels pending answer delivery. Opening a notebook refreshes history.

`App` derives the active notebook and tab from the URL instead of duplicating
navigation in component state. `setTab` navigates to a tab URL; `openNotebook`
navigates to Chat; `returnHome` navigates to `/`; `logout` replaces the current
history entry with `/`. The route effect clears pending presentation and drafts,
cancels the old reader, and invalidates the destination message query. Session
restoration/sign-in preserve deep links. Read-query failures remain visible.

Production hosting must serve `frontend/dist/index.html` for unknown frontend
paths (SPA history fallback). Keep API paths on the configured backend origin;
never rewrite API requests to the SPA. Vite's development server supplies this
fallback locally.

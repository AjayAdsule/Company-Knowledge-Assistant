# Frontend rules

Read the root AGENTS.md, the Frontend sections of docs/progress.md and task.md,
and docs/frontend.md before changing this app. Discuss new slices before coding.

- Use React, TypeScript, Vite and TanStack Query v5. Keep server data in query
  caches; use component state for drafts, navigation and in-flight presentation.
- Put backend contracts in src/types.ts, transport in src/api.ts, and query keys,
  queries and mutations in src/queries.ts. UI components orchestrate these hooks.
- Match backend Pydantic field names, optionality and response fields. Update both
  sides and docs/frontend.md whenever the public contract changes.
- Scope cache keys by account and chat. Clear caches on logout/401. Prevent late
  requests from changing another notebook or a signed-out user's screen.
- Use mutations for writes with automatic retries disabled. Stream authenticated
  POST requests with fetch and AbortController. Never put tokens in URLs.
- Decode NDJSON across arbitrary byte boundaries. Require a complete event;
  handle error events and unexpected EOF. Show streamed answer previews with an
  explicit not-yet-validated label. Never show raw JSON, reasoning or provisional
  citations. On complete, replace the preview with the validated result; on error,
  remove it. Only validated answers may enter history or the query cache.
- Stop receiving on navigation/logout/unmount. Explain that aborting delivery does
  not guarantee cancellation of generation or persistence. Refresh history before
  manually resending an uncertain request.
- Poll indexing through TanStack Query; stop on completion, failure or read error.
  Invalidate the originating notebook's source list when indexing completes.
- Keep labels, keyboard access, responsive layouts and accessible status/error
  messages. Render answer text safely; never inject model-generated HTML.
- Keep secrets out of VITE_* variables, logs and commits. Studio remains disabled
  until real backend generation routes exist.
- Write tests only when requested. Record build/check results honestly in
  docs/progress.md; do not commit or push without explicit instruction.
- Use React Router for client navigation. URLs own notebook/tab selection;
  preserve deep links through sign-in and support back/forward and unknown routes.
  Document the SPA index.html fallback when changing deployment instructions.

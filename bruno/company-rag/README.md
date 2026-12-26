# Company RAG Bruno collection

Open this folder as a collection in Bruno and select the `local` environment.
Set `token` once in the environment editor; every authenticated request uses
that same Bearer token. Run `Login` to get a token from the API, then paste the
returned `access_token` into `token`. The token variable is marked secret.

The environment also has `chatId`, `documentId`, and `jobId` variables for
requests that depend on earlier responses. Copy those IDs from responses into
the environment when needed.

Start the local API with:

```bash
uv run uvicorn 'company_rag.main:create_app' --factory --reload
```

Start the worker separately with `uv run company-rag worker` for uploads.

The document collection also includes Multi-search, RRF search, and Answer from
chat. These requests use the existing chatId and token variables and expose the
optional expansion flags in their JSON bodies.

# People Notebook frontend

This Vite, React, and TypeScript app contains the employee knowledge workspace.
It uses the FastAPI auth, chat, upload, job-status, and citation-validated answer
routes. NotebookLM's Sources, Chat, and Studio sections are represented; Studio
generation actions stay unavailable until the backend supports them.

Server data uses TanStack Query. Chat uses authenticated NDJSON streaming of
provisional answers followed by final validation. See [contracts and behavior](../docs/frontend.md) and
[frontend rules](AGENTS.md).

## Run locally

```sh
npm install
npm run build
npm run dev
```

Copy `.env.example` to `.env.local` and set `VITE_GOOGLE_CLIENT_ID` to the
public Google OAuth web client ID. Set the same ID as `GOOGLE_OAUTH_CLIENT_ID`
in the backend `.env` and register `http://127.0.0.1:5173` as an authorized
JavaScript origin in Google Cloud. Do not put a Google client secret in the
frontend. `VITE_API_BASE_URL` defaults to `http://127.0.0.1:8000`.

The backend must be running with migrations applied through `0008`. See the
Frontend and Backend workstreams in the root `task.md` for the API integration
and next slices.

Client navigation uses React Router: `/` and `/notebooks/:chatId/{chat,sources,studio}`.
Production hosting must serve `dist/index.html` for frontend deep links; keep API
requests routed to the backend. Sign-in preserves the requested notebook URL.

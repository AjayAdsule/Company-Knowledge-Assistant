# Redis and BullMQ ingestion

> Updated 2026-12-19. A5a connectivity is verified. Producer and worker code
> are implemented with runtime acceptance pending. Earlier diagnostic evidence
> below does not verify the newest upload flow.

## Summary and purpose

A5a provisions Redis and a reusable asynchronous BullMQ connection. A producer
adds a job, Redis holds it, and a separate worker consumes it when started. For example, the
upload producer submits an internal document ID for indexing.
The current checkpoint proves queue connectivity with a harmless test job.

## Source and flow

`compose.yaml`: Redis 7, localhost:6379, persistent redis_data volume, AOF enabled
and noeviction policy. `core/config.py`: QueueSettings. The async context manager
`integrations/ingestion_queue.py:open_queue` owns and closes each BullMQ Queue.
`services/queue_service.py:check_queue` adds, reads and removes a diagnostic job.
`cli.py` exposes it through the unified CLI.

CLI → queue service → BullMQ producer → Redis → read job and waiting state →
remove that job → close connection. No worker or model calls are involved.

## Settings and example

The first A5b slice adds `schemas/job.py:IngestionJobPayload`. It requires a
UUID `document_id` and rejects additional fields. The producer serializes it for BullMQ, and the worker validates received data.

```python
from company_rag.schemas.job import IngestionJobPayload

payload = IngestionJobPayload(document_id="9e2a6fe3-4331-4a7c-a86f-e364cf514480")
data = payload.model_dump(mode="json")
# {"document_id": "9e2a6fe3-4331-4a7c-a86f-e364cf514480"}
received = IngestionJobPayload.model_validate(data)
```

The UUID type checks format. It does not establish file existence or ownership.
The producer uses index-{document_id} as the job ID. This schema itself has no
settings or network calls.

REDIS_URL defaults to redis://127.0.0.1:6379/0; INGESTION_QUEUE_NAME defaults to
document-ingestion. QUEUE_OPERATION_TIMEOUT_SECONDS defaults to 5 (maximum 60),
bounding each operation and shutdown. No model or authentication credentials
are needed for this CLI check. The local Redis port is bound to localhost.

```sh
docker compose up -d --wait redis
uv run company-rag queue-check
```

Expected output: `Queue check passed: diagnostic job read back in waiting state and removed.`
The diagnostics queue appends `-diagnostics` to the configured ingestion queue
name so a future indexing worker cannot consume these checks. Payload contains
only a diagnostic boolean; a random job ID avoids collisions.

## Failures and limits

The first A6 code slice defines a public status response with job ID, document
ID and waiting/running/completed/failed state. `authorize_job` in
`services/job_status_service.py` checks the canonical `index-{document UUID}`
form against the signed-in user's upload record before a future queue read.
Invalid IDs and other owners receive the same safe not-found error. For example,
Alice's upload can be resolved for Alice but not Bob. The authenticated
`GET /jobs/{job_id}` route now checks ownership, reads the retained BullMQ job,
and returns only job ID, document ID and status. For example, an `active` job
appears as `running`. `wait`, `waiting`, `delayed`, `prioritized`, and
`waiting-children` appear as `waiting`; `completed` and `failed` retain their
names. Missing/expired jobs return 404. Queue failures, malformed payloads and
unrecognized states return safe 503 responses without raw worker errors.
The route does not expose the PDF path, job payload, failure reason or result.

## Check the local upload-to-status flow

Use the configured `.env` and a text-based PDF. In separate terminals from the
project root:

```sh
docker compose up -d --wait
uv run alembic upgrade head
uv run uvicorn company_rag.main:create_app --factory --reload
```

```sh
uv run company-rag worker
```

Open `http://127.0.0.1:8000/docs`. Register a new test account with
`POST /auth/register`, then call `POST /auth/login` and use **Authorize** with
its `access_token`. Upload a text-based PDF with `POST /upload-document`.
Expect HTTP 202 with `document_id` and `job_id`. Call `GET /jobs/{job_id}` with
that ID. It should report `waiting` or `running`, then `completed` if indexing
succeeds (a fast job may already be completed on the first read). A worker
failure reports `failed`; the public response omits its raw error. Log in as
another account and request the same job ID: expect 404. A request without a
token returns 401. A malformed or expired job ID returns 404. API and worker
must use the same local upload directory and queue settings.


Unavailable Redis, invalid data/state or timeouts return a nonzero CLI exit with
a safe error message. Connections close on success and failures. Failed reads
still attempt job removal. A timeout during add or a Redis outage during cleanup
can leave a diagnostic job in the diagnostics queue; no ingestion data is affected.
Queue metadata/event keys may remain after removing the job. No broad queue purge
or database flush is performed. AOF uses Redis's default every-second fsync, so
this is not a zero-loss durability guarantee. Preserve redis_data when stopping.

Uploads return 202 after enqueue confirmation. Queue errors retain the upload
and return safe 503 with its document ID. POST /documents/{id}/enqueue checks
ownership and file existence before resubmitting the same job ID. It confirms
submission, without restarting a failed job. Completed/failed jobs are retained;
removing them permits a new submission with the same ID.

Run `uv run company-rag worker` to start the separate worker. It processes one
job at a time with one processing attempt and one allowed stalled-job recovery.
SIGINT/SIGTERM waits for active indexing. The worker calls
services/pdf_indexing_service.py:index_uploaded_pdf in a thread. Uploaded vectors
are stored in uploaded_documents, outside existing policy search. No authorized
upload retrieval is implemented yet. The user reports that the local
upload/worker/status flow works; failure and retention behavior is not yet
recorded. Offline job-status and repository tests pass without Redis.

## Verification and dependencies

Official BullMQ Python 3.7.1 resolved with Redis Python client 8.1.0 on Python 3.12.
The client is a BullMQ dependency. Live local check added and read back a waiting
job, removed it and closed the queue. Docker reports Redis healthy; AOF and
noeviction verified. 315 offline tests pass, including closure on errors/timeouts,
cleanup after read failures and sanitized CLI errors. Sync and lint pass; full
formatting flags only the unchanged weather exercise.

Sources: [official Python API](https://docs.bullmq.io/python/),
[Redis persistence guidance](https://docs.bullmq.io/guide/going-to-production).

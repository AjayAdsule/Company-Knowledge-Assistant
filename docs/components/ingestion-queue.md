# Redis and BullMQ connection

## Summary and purpose

A5a provisions Redis and a reusable asynchronous BullMQ connection. A producer
adds a job, Redis holds it, and a worker will later consume it. For example, an
upload producer will eventually submit an internal document ID for indexing.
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

Unavailable Redis, invalid data/state or timeouts return a nonzero CLI exit with
a safe error message. Connections close on success and failures. Failed reads
still attempt job removal. A timeout during add or a Redis outage during cleanup
can leave a diagnostic job in the diagnostics queue; no ingestion data is affected.
Queue metadata/event keys may remain after removing the job. No broad queue purge
or database flush is performed. AOF uses Redis's default every-second fsync, so
this is not a zero-loss durability guarantee. Preserve redis_data when stopping.

Uploads still return 201 stored. A5b will enqueue document IDs after saving, and
A5c will add the separate worker and explicit retry/backoff policy. This diagnostic
does not prove ingestion, worker execution, job-status authorization or restart recovery.

## Verification and dependencies

Official BullMQ Python 3.7.1 resolved with Redis Python client 8.1.0 on Python 3.12.
The client is a BullMQ dependency. Live local check added and read back a waiting
job, removed it and closed the queue. Docker reports Redis healthy; AOF and
noeviction verified. 315 offline tests pass, including closure on errors/timeouts,
cleanup after read failures and sanitized CLI errors. Sync and lint pass; full
formatting flags only the unchanged weather exercise.

Sources: [official Python API](https://docs.bullmq.io/python/),
[Redis persistence guidance](https://docs.bullmq.io/guide/going-to-production).

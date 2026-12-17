# Local databases

## Purpose and source

`compose.yaml` provisions PostgreSQL for accounts/ownership and Qdrant for policy
vectors. Docker images run the databases; Python repositories connect to their
localhost ports. This makes database provisioning reproducible for a fresh clone.

## Flow and settings

`docker compose up -d` → persistent containers/volumes → API and CLI connect.
PostgreSQL uses localhost:5433, POSTGRES_PASSWORD and auth_postgres_data.
Qdrant uses localhost:6333 and qdrant_data mounted at /qdrant/storage.
The HTTP Qdrant client does not require the gRPC port to be exposed.
The project name remains derived from the checkout directory, preserving the
existing PostgreSQL volume in this checkout. Ports bind to localhost only.

## Example

```sh
uv sync
# Configure .env from .env.example; see authentication.md.
docker compose up -d
uv run alembic upgrade head
```

Open http://localhost:6333/dashboard. Index your own local policy PDFs through
the existing CLI to populate company_policies. Database provisioning does not
supply private PDFs or run ingestion automatically.

## Existing Qdrant data on this machine

The ignored `compose.override.yaml` maps qdrant_data to the existing external
volume langchain_qdrant_data. It is intentionally not included for fresh clones.
The old langchain-qdrant-1 container is retained, stopped; never run both containers
against the same storage. No data copying, deletion or reindexing is required.

For another existing installation, stop its Qdrant container, then create a local
compose.override.yaml using its actual volume name:

```yaml
volumes:
  qdrant_data:
    external: true
    name: YOUR_EXISTING_VOLUME
```

## Failures and limits

Port already allocated: stop the other database container first. Do not delete
its data. Missing external volume: correct the local override, or remove that
machine-specific override to create a fresh project volume. Stop services with
`docker compose stop`. Do not use `down -v` for a database you intend to preserve.
Changing the PostgreSQL environment password does not change an initialized
account password. Qdrant uses the upstream latest image, so future pulls can
change versions; plan upgrades and backups before pulling over valuable data.

## Status

Project provisioning added; see progress.md for observed verification. Redis is also provisioned on localhost:6379 with persistent redis_data;
see [queue connection](ingestion-queue.md). The upload handoff and worker remain future work. Reference: [Qdrant local quickstart](https://qdrant.tech/documentation/quickstart/).

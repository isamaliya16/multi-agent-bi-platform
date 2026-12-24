# Deployment

## Docker Compose (not yet tested: no Docker images could be pulled where this was built)

    cp .env.example .env      # set JWT_SECRET and POSTGRES_PASSWORD
    docker compose up --build # http://localhost:8080

Ollama runs on the host. On Linux it must listen beyond localhost (OLLAMA_HOST), restricted by your firewall.

## Hosted
- Frontend: any static host; set `VITE_API_URL` to the backend origin at build time and `CORS_ORIGINS` on the backend.
- Backend and worker: two processes from the backend image sharing the database AND the storage volume.
  If your host cannot share a disk between services, run both on one server, or add object storage first.
- Model: a hosted OpenAI-compatible API (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`). A cloud backend cannot reach your laptop's Ollama.
- Database: managed PostgreSQL with backups.
- Monitoring: `/health`, JSON logs, the Audit page. No external error tracker is wired in.
